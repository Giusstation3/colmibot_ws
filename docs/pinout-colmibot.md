# COLMIBOT: pinout de la ESP32

```mermaid
flowchart LR
  subgraph PI["Raspberry Pi 5"]
    ROS["ROS 2 Jazzy"]
  end
  C920["Logitech C920"] -- USB --> ROS
  PS5["Control PS5"] -- Bluetooth --> ROS
  ROS <-- "USB (programa y control)" --> ESP["ESP32 DevKit v1"]
  ESP -- "PWM1 27, DIR1 14, PWM2 25, DIR2 26, GND" --> DRV["Cytron MDD10A"]
  DRV -- "M1A / M1B" --> MI["Motor izquierdo 30:1"]
  DRV -- "M2A / M2B" --> MD["Motor derecho 30:1"]
  MI -- "Encoder A 34, B 35" --> ESP
  MD -- "Encoder A 32, B 33" --> ESP
  ESP <-- "SDA 21, SCL 22" --> I2C(("Bus I2C"))
  I2C <--> IMU["IMU BMI270"]
  I2C <--> T1["ToF VL53L0X A"]
  I2C <--> T2["ToF VL53L0X B"]
  I2C <--> T3["ToF VL53L0X C"]
  ESP -- "XSHUT 23" --> T1
  ESP -- "XSHUT 19" --> T2
  ESP -- "XSHUT 18" --> T3
```

Los ToF A, B y C corresponden a izquierdo, frontal y derecho; falta identificar cuál es cuál.

Fuente: `PinOut ESP32 Colmibot.xlsx`, hoja `Señales (2)`, versión del 4 dic 2026. Incluye aclaraciones de Pablo del 4 dic. El robot venía prearmado por el profesor y el equipo reporta que funciona; **sin verificar con multímetro**. El trabajo del equipo son los pines. No suponer lo marcado PENDIENTE.

## Hardware
| Pieza | Dato |
|---|---|
| MCU | ESP32 DevKit v1 (30 pines) en placa de expansión (filas S/V/G, jumper 5V/3.3V para V, header I2C D22 D21 VCC GND, entrada DC 6.5-16 V o USB) |
| Driver | Cytron MDD10A, 5-30 V, 10 A por canal, lógica 3.3-5 V, PWM hasta 20 kHz. PWM bajo = freno; DIR fija el sentido |
| Motores | 2 x Pololu #4752: 30:1, 12 V, 330 rpm en vacío, paro 5.5 A, encoder 1920 cuentas/vuelta de salida (contando 4 flancos) |
| Cables del motor | rojo y negro: motor; verde: GND encoder; azul: Vcc encoder (3.5-20 V); amarillo: A; blanco: B. Salidas A/B de 0 V a Vcc |
| IMU | BMI270, módulo UNIT DevLab (uelectronics), 3.3 V, I2C 0x68 (SDO bajo) o 0x69 (SDO alto) |
| ToF | 3 x VL53L0X (confirmado): izquierdo, frontal y derecho; dirección de fábrica 0x29 |
| Geometría (URDF) | radio de rueda 0.030 m, separación 0.174 m |

## Pines
| GPIO | Función | Dirección | Alimentación en la fila |
|---|---|---|---|
| 27 | PWM1 (motor izquierdo) | salida | - |
| 14 | DIR1 (motor izquierdo) | salida | - |
| 25 | PWM2 (motor derecho) | salida | - |
| 26 | DIR2 (motor derecho) | salida | GND hacia MDD10A |
| 34 | Encoder izquierdo A | entrada (solo entrada, sin pull-up) | VCC y GND encoder; voltaje PENDIENTE |
| 35 | Encoder izquierdo B | entrada (solo entrada, sin pull-up) | - |
| 32 | Encoder derecho A | entrada | VCC y GND encoder; voltaje PENDIENTE |
| 33 | Encoder derecho B | entrada | - |
| 21 | I2C SDA (ToF + IMU) | I2C | GND, VIN 3-5 V |
| 22 | I2C SCL (ToF + IMU) | I2C | - |
| 23 | XSHUT ToF A | salida | - |
| 19 | XSHUT ToF B | salida | GND, VIN 3-5 V |
| 18 | XSHUT ToF C | salida | GND, VIN 3-5 V |

Sin uso en la hoja: 36, 39, 1 (TX0), 3 (RX0), 5, 17, 16, 4, 2, 15, 12, 13.

Header I2C: D22 = SCL, D21 = SDA, VCC y GND = alimentación de la BMI270.
Salidas MDD10A: M1A/M1B = motor izquierdo; M2A/M2B = motor derecho. Conector de control: GND, PWM2, DIR2, PWM1, DIR1.

## Notas para firmware
- I2C: `Wire.begin(21, 22)`.
- Arranque de ToF: los 3 XSHUT en bajo; activar uno por uno y asignar direcciones distintas (ej. 0x30, 0x31, 0x32). Se pierden al apagar.
- Un motor va montado en espejo: el signo de su encoder y su DIR se determinan probando con las ruedas en el aire.
- GPIO1 y 3 quedan libres para el serial por USB.

## PENDIENTE
1. Voltaje real de VCC de los encoders. La hoja dice "5.3 a 20 V" (izq.) y "3.5" (der.). Los GPIO trabajan a 3.3 V: con 5 V hace falta divisor o conversor de nivel.
2. Posición del jumper del riel V. Con la BMI270 en VCC del header debe dar 3.3 V (medir).
3. Qué XSHUT (23, 19, 18) corresponde a izquierdo, frontal y derecho (se identifica probando). Los ToF se alimentan de la columna V de las filas D18, D19 y D21.
4. Resuelto: el ToF es VL53L0X (la pieza L1X del CAD no aplica).
5. BMI270: estado de CS y SDO, y dirección real (escaneo I2C).
6. Enlace ESP32-Raspberry: por USB (cable USB-C según Pablo; la Pi programa y controla la ESP32). Faltan puerto, baudios, protocolo y firmware.
7. Distribución de potencia: fuera del alcance del equipo (armado por el profesor).

## Erratas en la hoja
`BMI207` -> BMI270; `VL53L0` -> VL53L0X; `ECP 32` -> ESP32.
