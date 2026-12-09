#!/usr/bin/env bash
# Empareja un control por Bluetooth con la Raspberry Pi del robot.
# Se corre una sola vez, en la Pi. Despues el control queda como confiable
# y se reconecta solo cada vez que se enciende.
#
# Uso:
#   bash src/joystick_teleop/scripts/conectar_control.sh [nombre]
#   nombre: parte del nombre Bluetooth del control (por defecto "Xbox";
#           para el de PS5, "DualSense" o "Wireless Controller").
#
# Antes de correrlo, poner el control en modo de emparejar:
#   Xbox: encenderlo y mantener el boton pequeno junto al puerto USB
#         hasta que el logo parpadee rapido.
#   PS5:  mantener Create + PS hasta que la luz parpadee rapido.

set -u
NOMBRE="${1:-Xbox}"
ESPERA_BUSQUEDA=20

echo "== 1/4 Bluetooth de la Raspberry =="
sudo rfkill unblock bluetooth
sudo systemctl enable --now bluetooth
sleep 2
if ! bluetoothctl show | grep -q "Powered: yes"; then
    bluetoothctl power on > /dev/null
    sleep 2
fi
if ! bluetoothctl show | grep -q "Powered: yes"; then
    echo "ERROR: el Bluetooth de la Raspberry no enciende (revisar con: bluetoothctl show)"
    exit 1
fi

MAC=$(bluetoothctl devices Paired | grep -i -- "$NOMBRE" | awk '{print $2}' | head -n 1)
if [ -n "$MAC" ]; then
    echo "== 2/4 El control ya estaba emparejado: $MAC =="
else
    echo "== 2/4 Buscando el control durante $ESPERA_BUSQUEDA s (debe parpadear rapido) =="
    bluetoothctl --timeout "$ESPERA_BUSQUEDA" scan on > /dev/null 2>&1
    MAC=$(bluetoothctl devices | grep -i -- "$NOMBRE" | awk '{print $2}' | head -n 1)
    if [ -z "$MAC" ]; then
        echo "ERROR: no se encontro ningun dispositivo con '$NOMBRE'. Dispositivos vistos:"
        bluetoothctl devices
        echo "Poner el control en modo de emparejar y volver a correr el script."
        exit 1
    fi
    echo "Control encontrado: $(bluetoothctl devices | grep -- "$MAC")"
    echo "   Emparejando..."
    { echo "agent NoInputNoOutput"; echo "default-agent"; echo "pair $MAC"; sleep 15; echo "quit"; } \
        | bluetoothctl > /tmp/emparejar_control.log 2>&1
    if ! bluetoothctl info "$MAC" | grep -q "Paired: yes"; then
        echo "ERROR: no se pudo emparejar. Ultimas lineas de /tmp/emparejar_control.log:"
        grep -i -E "fail|error|pair" /tmp/emparejar_control.log | tail -n 5
        echo "Poner el control en modo de emparejar y volver a correr el script."
        exit 1
    fi
fi

echo "== 3/4 Marcando el control como confiable (para que se reconecte solo) =="
bluetoothctl trust "$MAC" > /dev/null

echo "== 4/4 Conectando =="
bluetoothctl connect "$MAC" > /dev/null 2>&1
for _ in 1 2 3 4 5; do
    bluetoothctl info "$MAC" | grep -q "Connected: yes" && break
    sleep 2
done

echo
bluetoothctl info "$MAC" | grep -E "Name|Paired|Trusted|Connected"
echo
if bluetoothctl info "$MAC" | grep -q "Connected: yes"; then
    echo "LISTO: el control quedo emparejado, confiable y conectado."
    echo "Desde ahora se reconecta solo al encenderlo con su boton."
    ls /dev/input/js* 2>/dev/null || echo "(/dev/input/js0 todavia no aparece; puede tardar unos segundos)"
else
    echo "Quedo emparejado y confiable, pero no conectado. Encender el control y revisar con:"
    echo "  bluetoothctl info $MAC"
    echo "Si se conecta y desconecta una y otra vez, anotarlo: con controles Xbox a veces"
    echo "hace falta instalar el controlador xpadneo en la Raspberry."
fi
