"""System: sums component contributions, derives and compiles the physics."""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import sympy as sp

from .component import Component, Namespace
from .integrators import rk4


class System:
    """A mechanical system described by generalized coordinates + components.

    Workflow (all lazy; triggered on first use)::

        derive()   symbolic Euler-Lagrange -> accelerations, energy, linearization
        compile()  lambdify (with common-subexpression elimination) -> numpy code
        step()     RK4 on the compiled function

    Changing a *parameter value* (``set_param``) never re-derives or re-compiles:
    parameters are ordinary arguments of the compiled function.  Only changing
    the *structure* (``add_component``) triggers a rebuild.
    """

    def __init__(self, name: str, coords: Sequence[str], components: Iterable[Component],
                 angular: Iterable[str] = (), equilibrium: Mapping[str, float] | None = None,
                 meta: Mapping[str, Any] | None = None, max_step: float = 1 / 500,
                 simplify: bool = True) -> None:
        self.name = name
        self.coords = list(coords)
        self.components = list(components)
        self.angular = set(angular)
        self.equilibrium = dict(equilibrium or {})
        self.meta: dict[str, Any] = dict(meta or {})
        self.max_step = max_step
        self.simplify = simplify
        self.param_version = 0
        self.time = 0.0
        self.state = np.zeros(2 * self.n)
        self._built = False
        self.params: dict[str, float] = {}
        self._collect()

    # ------------------------------------------------------------------ setup
    @property
    def n(self) -> int:
        return len(self.coords)

    def _collect(self) -> None:
        old = dict(self.params)
        params: dict[str, float] = {}
        for comp in self.components:
            for key, val in comp.params.items():
                if key in params and not math.isclose(params[key], val):
                    raise ValueError(f"shared parameter {key!r} has conflicting defaults")
                params[key] = val
        params.update({k: v for k, v in old.items() if k in params})
        inputs: list[str] = []
        for comp in self.components:
            inputs += [i for i in comp.inputs if i not in inputs]
        self.params = params
        self.param_names = list(params)
        self.input_names = inputs
        self.input_values = {k: 0.0 for k in inputs}
        self._pvec = np.array([params[k] for k in self.param_names], dtype=float)
        self.param_version += 1
        self._built = False

    def add_component(self, comp: Component) -> "System":
        """Add an element; the next use re-derives and re-compiles."""
        self.components.append(comp)
        self._collect()
        return self

    def find(self, cls: type) -> Component | None:
        return next((c for c in self.components if isinstance(c, cls)), None)

    # ------------------------------------------------------------- symbolics
    def _namespace(self) -> Namespace:
        ns = Namespace(
            q={n: sp.Symbol(n, real=True) for n in self.coords},
            qd={n: sp.Symbol(f"{n}_dot", real=True) for n in self.coords},
            p={n: sp.Symbol(n, real=True) for n in self.param_names},
            u={n: sp.Symbol(n, real=True) for n in self.input_names},
        )
        names = [s.name for d in (ns.q, ns.qd, ns.p, ns.u) for s in d.values()]
        dupes = {x for x in names if names.count(x) > 1}
        if dupes:
            raise ValueError(f"symbol names clash across coordinates/params/inputs: {sorted(dupes)}")
        return ns

    def derive(self) -> dict[str, Any]:
        """Euler-Lagrange equations solved for the accelerations (symbolic)."""
        ns = self._namespace()
        q = [ns.q[n] for n in self.coords]
        qd = [ns.qd[n] for n in self.coords]
        qdd = [sp.Symbol(f"{n}_ddot", real=True) for n in self.coords]

        T = sum((c.kinetic(ns) for c in self.components), sp.Integer(0))
        V = sum((c.potential(ns) for c in self.components), sp.Integer(0))
        R = sum((c.dissipation(ns) for c in self.components), sp.Integer(0))
        Q = [sp.Integer(0)] * self.n
        for comp in self.components:
            for name, expr in comp.forces(ns).items():
                Q[self.coords.index(name)] += expr
        L = T - V

        eqs = []
        for i in range(self.n):
            p_i = sp.diff(L, qd[i])
            ddt_p = sum(sp.diff(p_i, q[j]) * qd[j] + sp.diff(p_i, qd[j]) * qdd[j]
                        for j in range(self.n))
            eqs.append(ddt_p - sp.diff(L, q[i]) - Q[i] + sp.diff(R, qd[i]))
        A, b = sp.linear_eq_to_matrix(eqs, qdd)
        acc = A.LUsolve(b)
        if self.simplify:
            acc = acc.applyfunc(sp.simplify)

        self._ns, self._T, self._V = ns, T, V
        self._q, self._qd = q, qd
        self._acc = acc
        self.accelerations = {n: acc[i] for i, n in enumerate(self.coords)}
        return self.accelerations

    def _build(self) -> None:
        if self._built:
            return
        self.derive()
        ns = self._ns
        state_syms = self._q + self._qd
        input_syms = [ns.u[k] for k in self.input_names]
        param_syms = [ns.p[k] for k in self.param_names]
        f_expr = list(self._qd) + list(self._acc)

        # compile: lambdify with CSE -> straight-line numpy code
        self._f = sp.lambdify(state_syms + input_syms + param_syms, f_expr,
                              modules="numpy", cse=True)
        self._energy = sp.lambdify(state_syms + param_syms, self._T + self._V,
                                   modules="numpy", cse=True)

        # linearization about the equilibrium: only depends on parameters
        eq = {s: 0 for s in state_syms + input_syms}
        for name, val in self.equilibrium.items():
            eq[ns.q[name]] = val
        fm = sp.Matrix(f_expr)
        A_sym = fm.jacobian(state_syms).subs(eq)
        B_sym = fm.jacobian(input_syms).subs(eq) if input_syms else sp.zeros(2 * self.n, 0)
        self._A = sp.lambdify(param_syms, A_sym, modules="numpy", cse=True)
        self._B = sp.lambdify(param_syms, B_sym, modules="numpy", cse=True)
        self._built = True

    def compile(self) -> "System":
        self._build()
        return self

    # --------------------------------------------------------------- numerics
    def _deriv(self, s: np.ndarray, u: np.ndarray, pv: np.ndarray) -> np.ndarray:
        return np.array(self._f(*s, *u, *pv), dtype=float)

    def deriv(self, s: np.ndarray | None = None, u: Sequence[float] | None = None) -> np.ndarray:
        """ds/dt for state ``s`` (default: current) and inputs ``u``."""
        self._build()
        s = self.state if s is None else np.asarray(s, dtype=float)
        uv = np.array([self.input_values[k] for k in self.input_names] if u is None else u, dtype=float)
        return self._deriv(s, uv, self._pvec)

    def linearize(self) -> tuple[np.ndarray, np.ndarray]:
        """State-space matrices (A, B) at the equilibrium, for current parameters."""
        self._build()
        A = np.array(self._A(*self._pvec), dtype=float).reshape(2 * self.n, 2 * self.n)
        B = np.array(self._B(*self._pvec), dtype=float).reshape(2 * self.n, len(self.input_names))
        return A, B

    def energy(self, s: np.ndarray | None = None) -> float:
        self._build()
        s = self.state if s is None else s
        return float(self._energy(*s, *self._pvec))

    def step(self, dt: float, inputs: Mapping[str, float] | None = None) -> np.ndarray:
        """Advance ``dt`` seconds (zero-order-hold inputs), sub-stepping RK4."""
        self._build()
        for key, val in (inputs or {}).items():
            if key not in self.input_values:
                raise KeyError(f"unknown input {key!r}; have {self.input_names}")
            self.input_values[key] = float(val)
        u = np.array([self.input_values[k] for k in self.input_names])
        pv = self._pvec
        n = max(1, math.ceil(dt / self.max_step - 1e-9))
        h = dt / n
        s = self.state
        f = lambda x: self._deriv(x, u, pv)  # noqa: E731
        for _ in range(n):
            s = rk4(f, s, h)
        for name in self.angular:  # keep angles in [-pi, pi)
            i = self.coords.index(name)
            s[i] = (s[i] + math.pi) % (2 * math.pi) - math.pi
        self.state = s
        self.time += dt
        return s

    # ------------------------------------------------------------- parameters
    def set_param(self, name: str, value: float) -> None:
        """Change a parameter live (no re-derivation, no re-compile)."""
        if name not in self.params:
            raise KeyError(f"unknown parameter {name!r}")
        value = float(value)
        if self.params[name] != value:
            self.params[name] = value
            self._pvec[self.param_names.index(name)] = value
            self.param_version += 1

    def reset(self, state: Mapping[str, float] | None = None) -> None:
        """Zero the state (or set coordinates/velocities by name, e.g. ``th_dot``)."""
        self.state = np.zeros(2 * self.n)
        for name, val in (state or {}).items():
            if name in self.coords:
                self.state[self.coords.index(name)] = val
            elif name.endswith("_dot") and name[:-4] in self.coords:
                self.state[self.n + self.coords.index(name[:-4])] = val
            else:
                raise KeyError(name)
        self.time = 0.0

    def state_dict(self) -> dict[str, float]:
        d = {n: float(self.state[i]) for i, n in enumerate(self.coords)}
        d.update({f"{n}_dot": float(self.state[self.n + i]) for i, n in enumerate(self.coords)})
        return d

    def draw(self, surface: Any, view: Any) -> None:
        st = self.state_dict()
        for comp in self.components:
            comp.draw(surface, view, st, self.params)
