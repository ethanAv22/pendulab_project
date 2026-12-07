from pendulab.__main__ import main

if __name__ == "__main__":
    main([])                                              # Arduino if plugged in, else keyboard
    # main(["--keyboard"])                                # force the keyboard
    # main(["--start-auto"])                              # open with the computer balancing
    # main(["--system", "cart_pendulum_spring"])          # the spring demo
