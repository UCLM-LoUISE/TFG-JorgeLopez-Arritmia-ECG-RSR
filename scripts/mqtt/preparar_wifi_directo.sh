#!/usr/bin/env bash
# Ajuste temporal del host para Directo. No cambia perfiles ni reconecta la red.
set -u
export LC_ALL=C

warn() { printf '[Wi-Fi] %s\n' "$*" >&2; }
manual() {
  warn "No se ha podido desactivar o verificar el ahorro energético de $interface. Replay puede continuar."
  warn "Si la interfaz es Wi-Fi, ejecuta manualmente: sudo iw dev $interface set power_save off"
  warn "Alternativa: sudo iwconfig $interface power off"
}

if ! command -v ip >/dev/null 2>&1; then
  warn "Falta ip; no se ha ajustado la red. Replay puede continuar."
  warn "Para Directo, identifica tu interfaz Wi-Fi y ejecuta: sudo iw dev INTERFAZ set power_save off"
  exit 0
fi
# Consulta local de enrutamiento; no envía paquetes a 1.1.1.1.
if ! route=$(ip -4 route get 1.1.1.1 2>/dev/null); then
  warn "No hay una ruta de salida verificable; no se ha ajustado la red. Replay puede continuar."
  warn "Para Directo, identifica tu interfaz Wi-Fi y ejecuta: sudo iw dev INTERFAZ set power_save off"
  exit 0
fi
read -r -a fields <<< "$route"
interface=''
for ((i=0; i+1<${#fields[@]}; i++)); do
  if [[ ${fields[i]} == dev ]]; then interface=${fields[i+1]}; break; fi
done
if [[ ! $interface =~ ^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,14}$ ]]; then
  warn "La ruta no identifica una interfaz válida; no se ha ajustado la red."
  warn "Para Directo, identifica tu interfaz Wi-Fi y ejecuta: sudo iw dev INTERFAZ set power_save off"
  exit 0
fi
if [[ $interface == lo ]]; then
  printf '[Wi-Fi] La ruta es local; no requiere ajuste.\n'
  exit 0
fi

iw_command=$(command -v iw || true)
iwconfig_command=$(command -v iwconfig || true)
method=''; state=''; wireless=false
if [[ -n $iw_command ]] && "$iw_command" dev "$interface" info >/dev/null 2>&1; then
  wireless=true
  if output=$("$iw_command" dev "$interface" get power_save 2>/dev/null); then
    case "$output" in
      *'Power save: off'*) method=iw; state=off ;;
      *'Power save: on'*) method=iw; state=on ;;
    esac
  fi
fi
if [[ -z $method && -n $iwconfig_command ]]; then
  if output=$("$iwconfig_command" "$interface" 2>/dev/null) && [[ $output =~ IEEE[[:space:]]+802\.11 ]]; then
    wireless=true
    case "$output" in
      *'Power Management:off'*) method=iwconfig; state=off ;;
      *'Power Management:on'*) method=iwconfig; state=on ;;
    esac
  fi
fi
if [[ -z $method ]]; then
  if [[ $wireless == true || ( -z $iw_command && -z $iwconfig_command ) ]]; then manual
  else printf '[Wi-Fi] %s no acredita una conexión Wi-Fi; no se modifica.\n' "$interface"; fi
  exit 0
fi
if [[ $state == off ]]; then
  printf '[Wi-Fi] %s ya tiene el ahorro energético desactivado.\n' "$interface"
  exit 0
fi
if ! command -v sudo >/dev/null 2>&1; then manual; exit 0; fi
if [[ $method == iw ]]; then
  if ! sudo -n "$iw_command" dev "$interface" set power_save off 2>/dev/null; then manual; exit 0; fi
  output=$("$iw_command" dev "$interface" get power_save 2>/dev/null) || { manual; exit 0; }
  [[ $output == *'Power save: off'* ]] || { manual; exit 0; }
else
  if ! sudo -n "$iwconfig_command" "$interface" power off 2>/dev/null; then manual; exit 0; fi
  output=$("$iwconfig_command" "$interface" 2>/dev/null) || { manual; exit 0; }
  [[ $output == *'Power Management:off'* ]] || { manual; exit 0; }
fi
printf '[Wi-Fi] Ahorro energético desactivado temporalmente en %s para Directo.\n' "$interface"
printf '[Wi-Fi] El ajuste puede perderse al reconectar o reiniciar; no se ha cambiado el perfil de red.\n'
