// pendulab joystick + sensitivity knob  ->  serial lines "J,<joy>,<knob>\n"
//
// Wiring:  joystick VRx -> A0     sensitivity pot wiper -> A1
//          joystick +5V / pot end -> 5V     joystick GND / pot end -> GND
//
// Output: 115200 baud, ~200 Hz, values 0..1023.  Keep the stick centred while
// the Python app starts (it measures the centre then; press C in-app to redo).

const int JOY_PIN = A0;
const int KNOB_PIN = A1;
const unsigned long PERIOD_US = 5000;  // 200 Hz
unsigned long nextTick;

void setup() {
  Serial.begin(115200);
  nextTick = micros();
}

void loop() {
  unsigned long now = micros();
  if ((long)(now - nextTick) >= 0) {
    nextTick += PERIOD_US;
    int joy = analogRead(JOY_PIN);
    int knob = analogRead(KNOB_PIN);
    Serial.print("J,");
    Serial.print(joy);
    Serial.print(',');
    Serial.println(knob);
  }
}
