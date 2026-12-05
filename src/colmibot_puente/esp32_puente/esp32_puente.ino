// Puente Pi <-> ESP32 del COLMIBOT (por ahora solo motores)
// Recibe por serial una linea "M,izq,der" con el PWM de cada rueda (-255 a 255)
// y mueve los motores con la Cytron MDD10A. Pines segun docs/pinout-colmibot.md

#define PWM1 27  // motor izquierdo
#define DIR1 14
#define PWM2 25  // motor derecho
#define DIR2 26

#define FRECUENCIA_PWM 20000  // 20 kHz: la MDD10A acepta hasta 20 kHz y no se oye el chillido
#define TIEMPO_PARO 500       // ms sin recibir "M" antes de detener los motores

String linea = "";              // aqui se va juntando la linea que llega por serial
unsigned long ultimoComando = 0; // momento (ms) del ultimo "M" recibido

void setup() {
  Serial.begin(115200);

  pinMode(DIR1, OUTPUT);
  pinMode(DIR2, OUTPUT);
  analogWriteFrequency(PWM1, FRECUENCIA_PWM);
  analogWriteFrequency(PWM2, FRECUENCIA_PWM);

  detenerMotores();
}

void loop() {
  // Leemos letra por letra hasta que llegue el salto de linea
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      procesarLinea(linea);
      linea = "";
    } else if (c != '\r') {
      linea += c;
    }
  }

  // Paro de seguridad: si la Pi deja de mandar comandos, el robot se detiene
  if (millis() - ultimoComando > TIEMPO_PARO) {
    detenerMotores();
  }
}

void procesarLinea(String texto) {
  int izq, der;
  // sscanf separa los dos numeros; devuelve 2 si la linea tiene el formato correcto
  if (sscanf(texto.c_str(), "M,%d,%d", &izq, &der) == 2) {
    moverMotor(PWM1, DIR1, izq);
    moverMotor(PWM2, DIR2, der);
    ultimoComando = millis();
  }
}

// El signo da el sentido (DIR) y el valor absoluto la velocidad (PWM)
// Un motor va montado en espejo: si una rueda gira al reves, se corrige probando con las ruedas en el aire
void moverMotor(int pinPwm, int pinDir, int valor) {
  valor = constrain(valor, -255, 255);
  if (valor >= 0) {
    digitalWrite(pinDir, HIGH);
  } else {
    digitalWrite(pinDir, LOW);
  }
  analogWrite(pinPwm, abs(valor));
}

void detenerMotores() {
  analogWrite(PWM1, 0);
  analogWrite(PWM2, 0);
}
