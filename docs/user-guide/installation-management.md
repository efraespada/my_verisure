# Inventario y gestión de la instalación

Esta guía describe las funciones de la rama de implementación. Puedes consultar
las fichas en **Ajustes → Dispositivos y servicios → My Verisure → Dispositivos**.
La integración crea una ficha por cada dispositivo inequívoco del inventario
recibido durante el sondeo normal. Las fichas dependen del hub de la instalación.
El hub conserva las entidades de alarma y cámara existentes y sus automatizaciones.
La lista del proveedor puede variar por instalación y modelo.

En las opciones de la entrada, activa **Gestión de la instalación** para usar
las acciones desde **Herramientas para desarrolladores → Acciones**. Hace falta
una sesión de administrador de HA y que Verisure reconozca a la cuenta como
propietaria. Cada consulta exige las capacidades de la instalación y ocurre
bajo demanda. Los resultados privados se devuelven en la respuesta de la acción.

| Función | Acción | Disponibilidad |
|---|---|---|
| Nombre remoto | `my_verisure.rename_device` | Dispositivo activo en un panel FAST o FSW con servicio de gestión. El nombre admite de 1 a 11 letras ASCII, números o espacios. Se actualiza en la ficha cuando vuelve a llegar el inventario. |
| Modos del sensor | `my_verisure.get_sensor_modes`, `my_verisure.set_sensor_modes` | Contactos y fotodetectores admitidos. Parcial día y parcial noche son independientes. Total es fijo. |
| Timbre | `my_verisure.set_device_chime` | Contactos ShockSensor admitidos. El sonido depende también de la campana física del panel. |
| Tiempos de entrada y salida | `my_verisure.get_entry_exit_delays`, `my_verisure.set_entry_exit_delays` | Lectura por modo o por partición. La edición inicial abarca los cuatro tiempos de paneles FAST/FSW con servicio habilitado. Consulta las opciones admitidas antes de elegir valores. |
| Wi-Fi | `my_verisure.get_wifi_configuration` | Red configurada, si el panel la devuelve. Usa **Reconfigurar** en la entrada para añadir o cambiar una red WPA2 con el SSID manual. |
| Confort y clima | `my_verisure.get_comfort` | Temperatura, humedad y código de calidad de aire cuando el equipo los publica. La previsión exterior aparece en el campo `forecast`. |
| Llaves y mandos | `my_verisure.list_keys` | Alias, tipo, activación y seguimiento cuando el proveedor los devuelve. |
| Mantenimientos | `my_verisure.list_maintenance`, `my_verisure.list_maintenance_history` | Citas, fechas históricas y tipo de intervención, según servicio. |
| Sustitución de pilas | `my_verisure.list_battery_replacements` | Tareas de sustitución guiada y días restantes cuando están disponibles. |
| Rutinas | `my_verisure.list_routines` | Selecciona Smart Routines, rutinas legacy, Conéctame o programas de cerradura, según los servicios disponibles. |

En una ficha, cambiar el nombre local en HA sólo modifica su personalización.
Para editar el nombre en Verisure, selecciona el dispositivo en la acción
`rename_device`. Puedes usar un nombre local distinto.

Para cambiar el Wi-Fi, abre **Reconfigurar** en la entrada de My Verisure,
introduce el SSID y la contraseña WPA2 y confirma la operación. La contraseña
se utiliza durante ese flujo y se descarta al terminar. El panel puede perder
conexión mientras guarda la red. HA espera la confirmación y comprueba el SSID
reportado. Si el resultado queda sin confirmar, consulta la red actual antes
de repetir la operación.

Las escrituras esperan una confirmación con plazo. Si otra operación del panel
ya está en curso, vuelve a abrir la acción cuando termine. Verisure puede
pausar temporalmente las peticiones y la integración respeta esa pausa.

El registro de dispositivos funciona desde el primer inventario disponible.
Las nuevas consultas sólo se hacen al usar una acción. Las pruebas en esta
rama utilizan respuestas simuladas. El soporte real puede variar por panel,
cuenta y servicio habilitado. Consulta los [SDDs de gestión](../../specs/CATALOG.md)
para ver los flujos que todavía están en investigación.
