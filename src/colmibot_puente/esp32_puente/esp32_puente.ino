// Puente Pi <-> ESP32 del COLMIBOT (por ahora motores, encoders y ToF)
// Recibe por serial una linea "M,izq,der" con el PWM de cada rueda (-255 a 255)
// y mueve los motores con la Cytron MDD10A. Pines segun docs/pinout-colmibot.md
// Manda a la Pi una linea "E,izq,der" con las cuentas acumuladas de cada encoder
// y una linea "T,a,b,c" con la distancia en mm de los 3 ToF (A, B, C)

#include <Wire.h>
#include <VL53L0X.h>
#include "SparkFun_BMI270_Arduino_Library.h"

#define PWM1 27  // motor izquierdo
#define DIR1 14
#define PWM2 25  // motor derecho
#define DIR2 26

#define ENC_IZQ_A 34  // encoder izquierdo (34 y 35 son solo entrada)
#define ENC_IZQ_B 35
#define ENC_DER_A 32  // encoder derecho
#define ENC_DER_B 33

#define SDA_PIN 21  // bus I2C de los ToF y la IMU
#define SCL_PIN 22

#define FRECUENCIA_PWM 20000  // 20 kHz: la MDD10A acepta hasta 20 kHz y no se oye el chillido
#define TIEMPO_PARO 500       // ms sin recibir "M" antes de detener los motores
#define NIVEL_ADELANTE LOW    // nivel de DIR para ir hacia adelante; con HIGH las dos ruedas giraban al reves (probado con ruedas en el aire, 8 dic)
#define PERIODO_ENCODERS 20   // ms entre cada linea "E" (50 por segundo)
#define PERIODO_TOF 100       // ms entre cada linea "T" (10 por segundo)
#define PERIODO_IMU 20        // ms entre cada linea "I" (50 por segundo)
#define DIRECCION_IMU 0x69    // BMI270 con SDO en alto (visto con el escaner I2C)
#define MUESTRAS_SESGO 75     // lecturas del giroscopio para medir su sesgo (unos 1.5 s)
#define GRAVEDAD 9.80665      // m/s2 por cada g
#define GRADOS_A_RAD 0.0174533

// Con 1 las cuentas suben al ir hacia adelante; con -1 se invierte. Se ajusta probando
#define SIGNO_ENC_IZQ 1
#define SIGNO_ENC_DER -1  // el encoder derecho cuenta al reves: va montado en espejo (probado 8 dic)

// ToF A, B y C: pin XSHUT y direccion I2C que se les asigna (de fabrica todos son 0x29)
const int XSHUT_TOF[3] = {23, 19, 18};
const byte DIRECCION_TOF[3] = {0x30, 0x31, 0x32};
#define FUERA_DE_ALCANCE 8190  // lo que se manda si un ToF no ve nada o esta danado

String linea = "";              // aqui se va juntando la linea que llega por serial
unsigned long ultimoComando = 0; // momento (ms) del ultimo "M" recibido
unsigned long ultimoEnvio = 0;   // momento (ms) de la ultima linea "E" enviada
unsigned long ultimoTof = 0;     // momento (ms) de la ultima linea "T" enviada

VL53L0X tof[3];
bool tofVivo[3] = {false, false, false};  // true si el sensor dio medidas validas al arrancar

BMI270 imu;
bool imuVivo = false;
unsigned long ultimoImu = 0;  // momento (ms) de la ultima linea "I" enviada
// Sesgo del giroscopio (grados/s): lo que marca estando quieto; se resta de cada lectura
float sesgoGx = 0.0, sesgoGy = 0.0, sesgoGz = 0.0;

// Cuentas de los encoders; las cambian las interrupciones, por eso son volatile
volatile long cuentasIzq = 0;
volatile long cuentasDer = 0;
volatile uint8_t estadoIzq = 0;  // ultimo estado (A en el bit 1, B en el bit 0)
volatile uint8_t estadoDer = 0;

// Tabla de cuadratura: indice = (estado anterior * 4) + estado nuevo; da +1, -1 o 0 (rebote o salto invalido)
const int8_t TABLA_CUADRATURA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};

// Se ejecuta cada vez que A o B del encoder izquierdo cambian de nivel
void IRAM_ATTR interrupcionIzq() {
  uint8_t nuevo = (digitalRead(ENC_IZQ_A) << 1) | digitalRead(ENC_IZQ_B);
  cuentasIzq += TABLA_CUADRATURA[(estadoIzq << 2) | nuevo];
  estadoIzq = nuevo;
}

void IRAM_ATTR interrupcionDer() {
  uint8_t nuevo = (digitalRead(ENC_DER_A) << 1) | digitalRead(ENC_DER_B);
  cuentasDer += TABLA_CUADRATURA[(estadoDer << 2) | nuevo];
  estadoDer = nuevo;
}

void setup() {
  Serial.begin(115200);

  pinMode(DIR1, OUTPUT);
  pinMode(DIR2, OUTPUT);
  analogWriteFrequency(PWM1, FRECUENCIA_PWM);
  analogWriteFrequency(PWM2, FRECUENCIA_PWM);

  detenerMotores();

  // 34 y 35 no tienen pull-up interno; el encoder ya da nivel alto y bajo por si mismo
  pinMode(ENC_IZQ_A, INPUT);
  pinMode(ENC_IZQ_B, INPUT);
  pinMode(ENC_DER_A, INPUT);
  pinMode(ENC_DER_B, INPUT);
  estadoIzq = (digitalRead(ENC_IZQ_A) << 1) | digitalRead(ENC_IZQ_B);
  estadoDer = (digitalRead(ENC_DER_A) << 1) | digitalRead(ENC_DER_B);
  attachInterrupt(digitalPinToInterrupt(ENC_IZQ_A), interrupcionIzq, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_IZQ_B), interrupcionIzq, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_DER_A), interrupcionDer, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_DER_B), interrupcionDer, CHANGE);

  iniciarTof();
  iniciarImu();
}

// Enciende los ToF de uno en uno para darle a cada uno su direccion.
// El orden importa: primero setAddress y despues init. El pin XSHUT se suelta (INPUT)
// en vez de forzarlo a HIGH, como recomienda el fabricante.
void iniciarTof() {
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(100000);

  for (int i = 0; i < 3; i++) {
    pinMode(XSHUT_TOF[i], OUTPUT);
    digitalWrite(XSHUT_TOF[i], LOW);
  }
  delay(50);

  for (int i = 0; i < 3; i++) {
    pinMode(XSHUT_TOF[i], INPUT);
    delay(50);
    tof[i].setTimeout(100);
    tof[i].setAddress(DIRECCION_TOF[i]);
    bool inicio = tof[i].init();
    uint16_t d = 0;
    bool timeout = false;
    if (inicio) {
      tof[i].startContinuous(50);
      delay(120);
      d = tof[i].readRangeContinuousMillimeters();
      timeout = tof[i].timeoutOccurred();
      // Un sensor danado puede contestar al init y aun asi no dar medidas
      if (!timeout && d != 65535) {
        tofVivo[i] = true;
      } else {
        tof[i].stopContinuous();
      }
    }
    // Linea informativa para la Pi; empieza con # y puente_esp32 la ignora
    Serial.print("# ToF ");
    Serial.print((char)('A' + i));
    Serial.print(": init=");
    Serial.print(inicio ? "ok" : "FALLO");
    Serial.print(" lectura=");
    Serial.print(d);
    Serial.print(timeout ? " TIMEOUT" : "");
    Serial.println(tofVivo[i] ? " -> VIVO" : " -> descartado");
    if (!tofVivo[i]) {
      // Se apaga para que no moleste en el bus
      pinMode(XSHUT_TOF[i], OUTPUT);
      digitalWrite(XSHUT_TOF[i], LOW);
    }
  }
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

  // Cada PERIODO_ENCODERS ms mandamos las cuentas a la Pi
  if (millis() - ultimoEnvio >= PERIODO_ENCODERS) {
    ultimoEnvio = millis();
    Serial.print("E,");
    Serial.print(SIGNO_ENC_IZQ * cuentasIzq);
    Serial.print(",");
    Serial.println(SIGNO_ENC_DER * cuentasDer);
  }

  // Cada PERIODO_TOF ms mandamos las distancias de los ToF
  if (millis() - ultimoTof >= PERIODO_TOF) {
    ultimoTof = millis();
    enviarTof();
  }

  // Cada PERIODO_IMU ms mandamos la aceleracion y el giro de la IMU
  if (imuVivo && millis() - ultimoImu >= PERIODO_IMU) {
    ultimoImu = millis();
    enviarImu();
  }
}

void iniciarImu() {
  int8_t resultado = imu.beginI2C(DIRECCION_IMU);
  imuVivo = (resultado == BMI2_OK);
  Serial.print("# IMU: ");
  Serial.println(imuVivo ? "ok" : "FALLO");
  if (imuVivo) calibrarGiro();
}

// Mide el sesgo del giroscopio promediando lecturas con el robot QUIETO
void calibrarGiro() {
  float sx = 0.0, sy = 0.0, sz = 0.0;
  for (int i = 0; i < MUESTRAS_SESGO; i++) {
    imu.getSensorData();
    sx += imu.data.gyroX;
    sy += imu.data.gyroY;
    sz += imu.data.gyroZ;
    delay(20);
  }
  sesgoGx = sx / MUESTRAS_SESGO;
  sesgoGy = sy / MUESTRAS_SESGO;
  sesgoGz = sz / MUESTRAS_SESGO;
  Serial.print("# IMU sesgo giro (grados/s): ");
  Serial.print(sesgoGx, 3);
  Serial.print(" ");
  Serial.print(sesgoGy, 3);
  Serial.print(" ");
  Serial.println(sesgoGz, 3);
}

// Manda "I,ax,ay,az,gx,gy,gz": aceleracion en m/s2 y velocidad de giro en rad/s
void enviarImu() {
  imu.getSensorData();
  Serial.print("I,");
  Serial.print(imu.data.accelX * GRAVEDAD, 4);
  Serial.print(",");
  Serial.print(imu.data.accelY * GRAVEDAD, 4);
  Serial.print(",");
  Serial.print(imu.data.accelZ * GRAVEDAD, 4);
  Serial.print(",");
  Serial.print((imu.data.gyroX - sesgoGx) * GRADOS_A_RAD, 5);
  Serial.print(",");
  Serial.print((imu.data.gyroY - sesgoGy) * GRADOS_A_RAD, 5);
  Serial.print(",");
  Serial.println((imu.data.gyroZ - sesgoGz) * GRADOS_A_RAD, 5);
}

void enviarTof() {
  int mm[3];
  for (int i = 0; i < 3; i++) {
    mm[i] = FUERA_DE_ALCANCE;  // sensor danado o sin lectura: se reporta como "no veo nada"
    if (tofVivo[i]) {
      uint16_t d = tof[i].readRangeContinuousMillimeters();
      if (!tof[i].timeoutOccurred() && d != 65535 && d < FUERA_DE_ALCANCE) {
        mm[i] = d;
      }
    }
  }
  Serial.print("T,");
  Serial.print(mm[0]);
  Serial.print(",");
  Serial.print(mm[1]);
  Serial.print(",");
  Serial.println(mm[2]);
}

void procesarLinea(String texto) {
  int izq, der;
  // sscanf separa los dos numeros; devuelve 2 si la linea tiene el formato correcto
  if (sscanf(texto.c_str(), "M,%d,%d", &izq, &der) == 2) {
    moverMotor(PWM1, DIR1, izq);
    moverMotor(PWM2, DIR2, der);
    ultimoComando = millis();
  } else if (texto == "Z" && imuVivo) {
    // "Z": volver a medir el sesgo del giroscopio; el robot debe estar quieto
    calibrarGiro();
  }
}

// El signo da el sentido (DIR) y el valor absoluto la velocidad (PWM)
// Un motor va montado en espejo: si una rueda gira al reves, se corrige probando con las ruedas en el aire
void moverMotor(int pinPwm, int pinDir, int valor) {
  valor = constrain(valor, -255, 255);
  if (valor >= 0) {
    digitalWrite(pinDir, NIVEL_ADELANTE);
  } else {
    digitalWrite(pinDir, !NIVEL_ADELANTE);
  }
  analogWrite(pinPwm, abs(valor));
}

void detenerMotores() {
  analogWrite(PWM1, 0);
  analogWrite(PWM2, 0);
}
