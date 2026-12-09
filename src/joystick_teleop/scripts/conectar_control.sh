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
#
# Con un control de Xbox Series (Bluetooth LE) el script tambien deja
# configurado BlueZ (/etc/bluetooth/main.conf). Con la configuracion por
# defecto el control se empareja pero se cae a los 70 s y su luz parpadea
# sin parar. Antes de cambiarlo muestra que va a cambiar y pide confirmacion
# [s/N]; guarda una copia del archivo. Para correrlo sin preguntar:
#   CONFIRMAR_BLUEZ=s bash src/joystick_teleop/scripts/conectar_control.sh
# Si pregunto o reinicio bluetooth, antes de buscar el control pide ponerlo
# en modo de emparejar (ese modo dura poco).

set -u
NOMBRE="${1:-Xbox}"
ESPERA_BUSQUEDA=20
CONF=/etc/bluetooth/main.conf
CAMBIO_CONF=0
PREGUNTO=0

# Deja "clave = valor" en main.conf: cambia la linea (aunque este comentada)
# o, si no existe, la agrega debajo de su seccion.
poner_valor() {
    local seccion="$1" clave="$2" valor="$3"
    if grep -qE "^[[:space:]]*$clave[[:space:]]*=" "$CONF"; then
        sudo sed -i -E "s/^[[:space:]]*$clave[[:space:]]*=.*/$clave = $valor/" "$CONF"
    elif grep -qE "^#[[:space:]]*$clave[[:space:]]*=" "$CONF"; then
        sudo sed -i -E "0,/^#[[:space:]]*$clave[[:space:]]*=/ s/^#[[:space:]]*$clave[[:space:]]*=.*/$clave = $valor/" "$CONF"
    else
        sudo sed -i "/^\[$seccion\]/a $clave = $valor" "$CONF"
    fi
}

# Revisa si main.conf tiene lo que necesita el control de Xbox Series. Si falta
# algo, muestra el cambio y pide confirmacion. Si se acepta, guarda una copia,
# lo aplica, deja CAMBIO_CONF=1 y reinicia bluetooth.
configurar_bluez() {
    local faltan=() p r seccion clave valor
    while read -r seccion clave valor; do
        grep -qE "^$clave[[:space:]]*=[[:space:]]*$valor[[:space:]]*$" "$CONF" \
            || faltan+=("$seccion $clave $valor")
    done <<'FIN'
General Privacy device
General JustWorksRepairing confirm
LE MinConnectionInterval 7
LE MaxConnectionInterval 9
LE ConnectionLatency 0
LE ConnectionSupervisionTimeout 200
FIN
    if [ "${#faltan[@]}" = 0 ]; then
        echo "   Ya estaba configurado."
        return
    fi

    echo "   Se va a cambiar $CONF (copia en $CONF.bak-conectar_control):"
    for p in "${faltan[@]}"; do
        read -r seccion clave valor <<< "$p"
        echo "      [$seccion] $clave = $valor"
    done
    echo "   Es una configuracion del sistema de la Raspberry, no del proyecto:"
    echo "   Privacy = device puede afectar a otros aparatos Bluetooth."
    if [ -n "$MAC" ]; then
        echo "   Tambien se borrara el emparejado actual del control ($MAC) y se volvera a emparejar."
    fi
    if [ "${CONFIRMAR_BLUEZ:-}" != s ]; then
        PREGUNTO=1
        read -r -p "   Continuar? [s/N] " r || r=""
        case "${r,,}" in
            s|si) ;;
            *)
                echo "   No se cambio nada. Con un control de Xbox Series, sin esa configuracion,"
                echo "   el control suele caerse a los 70 s."
                return
                ;;
        esac
    fi

    [ -e "$CONF.bak-conectar_control" ] || sudo cp "$CONF" "$CONF.bak-conectar_control"
    for p in "${faltan[@]}"; do
        read -r seccion clave valor <<< "$p"
        poner_valor "$seccion" "$clave" "$valor"
    done
    CAMBIO_CONF=1
    echo "   Configuracion cambiada. Reiniciando bluetooth..."
    sudo systemctl restart bluetooth
    sleep 3
    bluetoothctl power on > /dev/null
}

echo "== 1/5 Bluetooth de la Raspberry =="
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

case "${NOMBRE,,}" in
    *xbox*)
        echo "== 2/5 Configuracion de BlueZ para el control de Xbox =="
        configurar_bluez
        ;;
    *)
        echo "== 2/5 Configuracion de BlueZ: no hace falta con este control =="
        ;;
esac

if [ -n "$MAC" ] && [ "$CAMBIO_CONF" = 1 ]; then
    # Un emparejado hecho con la configuracion anterior no sirve: se borra
    echo "== Borrando el emparejado anterior del control ($MAC) =="
    echo "   Se hizo con la configuracion anterior de BlueZ y no sirve."
    echo "   Se va a emparejar de nuevo: el control debe estar en modo de emparejar"
    echo "   (logo parpadeando rapido)."
    bluetoothctl remove "$MAC" > /dev/null
    MAC=""
fi
if [ -n "$MAC" ]; then
    echo "== 3/5 El control ya estaba emparejado: $MAC =="
else
    # Preguntar o reiniciar bluetooth toma tiempo y el modo de emparejar dura poco
    if [ "$PREGUNTO" = 1 ] || [ "$CAMBIO_CONF" = 1 ]; then
        read -r -p "   Pon el control en modo de emparejar (logo parpadeando rapido) y presiona Enter " _ || true
    fi
    echo "== 3/5 Buscando el control durante $ESPERA_BUSQUEDA s (debe parpadear rapido) =="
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

echo "== 4/5 Marcando el control como confiable (para que se reconecte solo) =="
bluetoothctl trust "$MAC" > /dev/null

echo "== 5/5 Conectando (hasta 15 s; el control debe estar encendido) =="
# Con el control apagado, connect se queda esperando: se corta a los 15 s
timeout 15 bluetoothctl connect "$MAC" > /dev/null 2>&1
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
    echo "Quedo emparejado y confiable, pero no conectado: el control parece apagado."
    echo "Enciende el control con su boton y vuelve a correr el script"
    echo "(o revisa con: bluetoothctl info $MAC)."
    echo "Si se conecta y desconecta una y otra vez con un control de Xbox, revisar que"
    echo "$CONF tenga Privacy = device y los valores de [LE] (los pone este script),"
    echo "reiniciar bluetooth y volver a correr el script."
fi
