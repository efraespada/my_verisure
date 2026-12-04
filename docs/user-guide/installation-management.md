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

## Panel y controles de dispositivo

La rama añade **My Verisure** a la barra lateral para administradores. Elige la
instalación antes de usar sus controles. **Actualizar vista** consulta el
catálogo local de HA; **Leer participación** solicita una lectura a Verisure.
Los dispositivos compatibles ofrecen nombre remoto, modo día, modo noche y
timbre del contacto según sus permisos. Las mismas acciones aparecen en el
apartado de configuración de cada ficha como texto, interruptores y botón de
lectura. El timbre se activa o desactiva; no modifica el volumen.

Los valores sin consultar, pendientes, caducados o sin confirmar no equivalen a
«desactivado». El panel indica origen y fecha, y muestra la última confirmación
por separado cuando existe. Gestión desactivada, permisos insuficientes o una
entrada sin actualizar impiden enviar cambios. Los scripts siguen necesitando
los permisos automáticos de cada acción. No se repiten cambios tras un error.

**Integración y ajustes protegidos** lleva a la integración, donde puedes abrir
**Reconfigurar** para el flujo privado de SMS o Wi-Fi existente. La rama de
desarrollo también incorpora **Renombrar una llave o mando** dentro del panel,
cuando los permisos de la instalación lo permiten. Elige la llave, confirma el
alias y selecciona expresamente un teléfono enmascarado. El campo privado del
código aparece después de que Verisure confirme el envío del SMS. Se bloquean
los otros controles hasta cerrar el formulario, que caduca a los cinco minutos.
Cerrar no deshace un cambio ya enviado; ante un resultado incierto, consulta el
alias antes de comenzar otra vez. El formulario no reintenta ni reenvía SMS.
En el FAST doméstico se verificó la apertura y la cancelación del formulario
integrado en `1a59d42`. El envío de SMS, el guardado y la restauración del alias
se verificaron en un despliegue anterior mediante **Reconfigurar**.
[Prueba doméstica del Llavero](../validation/2026-12-04-keyring-household-ha.md)

En la ficha, pulsa **Leer participación**. Para consultar el resultado nativo,
abre la entidad y sigue **Menú → Detalles → Atributos → Settings**.
`partial_day`, `partial_night` y `total` describen su participación. Un valor
actual caducado o sin confirmar se presenta como nulo; la última confirmación
conserva su fecha por separado. Desactivar Gestión impide usar el botón.

## Llavero

Con **Gestión de la instalación** habilitada, abre **My Verisure**, elige la
instalación y pulsa **Llavero → Consultar llaves y mandos**. Las llaves que HA
puede identificar tienen una ficha hija del dispositivo **Llavero**. **Abrir
ficha de Home Assistant** abre esa ficha.

**Nombre en Verisure** abre el editor privado para esa llave desde el panel.
En la ficha nativa, el botón genera un aviso de HA con un enlace al mismo
editor. El nombre habitual de la ficha es un nombre local de HA. Si la lectura
caduca, vuelve a pulsar **Consultar llaves y mandos**. Los controles de
activación requieren que Verisure identifique la llave física y permita el
cambio. El FAST de la prueba de campo ofreció seis fichas, dos alias editables
y cero controles de activación o desactivación.

## Alias de la instalación en Verisure

Desde la ficha de la instalación, **Abrir alias de la instalación en Verisure**
lleva al mismo formulario que el panel de My Verisure. Pulsa **Consultar alias
de la instalación**, escribe el nuevo alias y confirma el cambio. Home Assistant
vuelve a consultar a Verisure para verificarlo. El alias local se gestiona desde
la ficha de Home Assistant. La revisión caduca a los cinco minutos. Si Verisure
pide verificación, abre la app oficial y consulta el alias antes de repetir
el cambio. [Evidencia de la validación](../validation/2026-12-04-installation-alias.md)

## Inventario de cámaras Verisure

Desde la ficha de la instalación, **Abrir inventario de cámaras Verisure**
lleva a la misma vista del panel. Si Verisure ofrece este servicio y tienes
habilitada Gestión de la instalación, pulsa **Consultar inventario de cámaras**.
Abre el nombre de una cámara para ver el modelo y los permisos informados de
vídeo, galería, ajustes y foto. El inventario caduca a los cinco minutos y se
puede ocultar antes. El vídeo en directo y el cambio de alias de las cámaras
siguen pendientes de verificar con equipos compatibles.
[Evidencia de la consulta](../validation/2026-12-04-connected-camera-inventory.md)

## Cerraduras Verisure

Con Gestión de la instalación habilitada y una cerradura Verisure compatible,
pulsa **Consultar estado de las cerraduras** en el panel. Desde la ficha de la
instalación o de una cerradura admitida, **Abrir estado de cerraduras Verisure**
lleva a esa misma consulta. Verás el último estado comunicado de la cerradura
y su hora de observación cuando Verisure la informe. Los errores y el estado
desconocido aparecen por separado. La apertura de la puerta se consulta en la
sección de contactos magnéticos cuando existe un sensor compatible.
[Evidencia de la consulta](../validation/2026-12-04-smart-lock-status.md)

Para consultar los ajustes, abre **Ajustes de las cerraduras Verisure** y
pulsa **Consultar ajustes de la cerradura** en la tarjeta correspondiente.
La ficha de la cerradura tiene un acceso directo a esa tarjeta. La consulta
muestra el ajuste del asistente de puerta, el estado del cierre automático y
su tiempo cuando Verisure los informa. También indica cuándo recibió HA la
lectura. Puedes ocultarla o volver a consultarla cuando caduque.
[Evidencia de la consulta](../validation/2026-12-04-smart-lock-settings.md)

En un panel particionado con una cerradura compatible, la misma tarjeta
permite **Ajustar asistente de apertura**. Elige la duración y pulsa
**Confirmar y guardar asistente de apertura**. La tarjeta muestra el valor
después de que Verisure lo confirme mediante una nueva lectura.

Con una sola cerradura identificada en la instalación y una lectura completa,
la tarjeta ofrece **Ajustar cierre automático** y **Ajustar demora del cierre
automático**. Selecciona un cambio y pulsa **Confirmar y guardar cierre
automático**. El resultado se confirma mediante una lectura nueva del ajuste
y del inventario de cerraduras.
[Evidencia del cierre automático](../validation/2026-12-04-lock-autolock.md)

## Información del sistema Verisure

Desde la ficha de la instalación, **Abrir información del sistema Verisure**
lleva a esa sección del panel. Con Gestión de la instalación habilitada y el
servicio disponible, pulsa **Consultar información del sistema** para ver el
tipo de panel, su versión y la fecha de instalación que comunica Verisure. Los
campos ausentes aparecen como **No informado**. Puedes ocultar la consulta y la
vista la retira al caducar o al perder los permisos.
[Evidencia de la consulta](../validation/2026-12-04-system-information.md)

## Volumen de los teclados Verisure

Con Gestión de la instalación habilitada y un teclado SVK compatible, pulsa
**Abrir volumen de teclados Verisure** en su ficha o en la de la instalación.
Elige **Consultar niveles de sonido** en el teclado que quieras revisar. HA
muestra los ajustes de entrada y salida, sonidos generales y voz que informa
Verisure. La hora indica cuándo llegó la lectura y esta caduca a los cinco
minutos. Si Verisure informa de los tres niveles y se puede identificar el
teclado, elige los valores y pulsa **Guardar niveles de sonido**. HA confirma
el cambio al volver a leer los niveles. Si el guardado queda sin confirmar,
consulta el teclado antes de volver a intentarlo. El timbre de un contacto se
gestiona por separado. [Consulta](../validation/2026-12-04-svk-sound-levels.md) · [Edición](../validation/2026-12-04-svk-sound-edit.md)

## Destinos del timbre Verisure

Con Gestión de la instalación habilitada y un lector compatible, abre
**Destinos del timbre Verisure** desde el panel, la ficha del lector o la ficha
de la instalación. Pulsa **Consultar destinos del timbre** para ver los
teclados que Verisure lista como destinos en esa instalación. La vista indica
si la respuesta carece de destinos, si Verisure no los informa o si alguno
no coincide con los dispositivos registrados en HA. La hora indica cuándo
llegó la consulta. [Evidencia](../validation/2026-12-04-doorbell-routing.md)

## Cerrar puerta sin autenticación

En un panel particionado compatible, abre este apartado desde la ficha
del lector, la ficha de la instalación o el panel de My Verisure. Pulsa
**Consultar ajustes de lectores** para ver el ajuste guardado de cada
lector y el resumen de la instalación. Una lectura incompleta deja el
ajuste general sin confirmar. Consultar este apartado no acciona la puerta.

Con una lectura completa, elige **Permitir el cierre sin autenticación** o
**Pedir autenticación para cerrar**. La revisión indica que la selección se
aplica a todos los lectores de la instalación. **Guardar para todos los
lectores** comprueba los valores actuales, solicita el cambio y verifica el
resultado con otra lectura. Si Verisure deja el resultado pendiente, vuelve
a consultar los lectores antes de reintentar.
[Consulta](../validation/2026-12-04-reader-quick-locking.md)
· [Edición](../validation/2026-12-04-reader-quick-locking-edit.md)

## Alimentación del panel Verisure

Abre **Alimentación del panel Verisure** en el panel o desde la ficha de la
instalación. Con Gestión de la instalación habilitada y el servicio disponible,
verás si Verisure comunica red eléctrica, alimentación restablecida,
funcionamiento con batería o ausencia de red. El panel indica cuándo recibió
Home Assistant la lectura. Abrir la vista reutiliza el sondeo habitual y la
lectura caduca después de un intervalo de sondeo más un minuto.
[Evidencia de la consulta](../validation/2026-12-04-panel-power-status.md)

## Avisos del panel Verisure

En My Verisure, pulsa **Ver avisos del último sondeo**. También puedes abrir la
misma sección con **Abrir avisos del panel Verisure** en la ficha de la instalación.
La vista requiere Gestión de la instalación y acceso de administrador en HA y
de propietario en Verisure. Muestra los avisos que Verisure comunicó, como
manipulación, zona abierta, batería baja o fallos de alimentación, y cuándo los
recibió HA. Indica si la lectura falta, ha caducado o está incompleta. Para ver
el sondeo más reciente, pulsa de nuevo. La vista consulta la lectura local de HA.
[Evidencia de validación](../validation/2026-12-04-panel-exceptions.md)

## Suspensiones de sensores Verisure

En **Suspensiones de sensores Verisure**, elige toda la instalación o un
detector y pulsa **Consultar suspensiones**. Puedes abrir esta sección desde
la ficha de la instalación o de un detector compatible. La ficha de un detector
lo deja seleccionado. La vista muestra las fechas y horas comunicadas por
Verisure. Para un detector, también muestra su estado cuando Verisure lo
confirma. La consulta requiere Gestión de la instalación y acceso de
administrador en HA y de propietario en Verisure.
[Evidencia de la consulta](../validation/2026-12-04-sensor-suspensions.md)

## Estado del servicio Conéctame

Desde la ficha de la instalación, **Abrir estado del servicio Conéctame** lleva
a esa sección del panel. Si tienes habilitada Gestión de la instalación y
Verisure ofrece el servicio, pulsa **Consultar estado de Conéctame**. Verás si
el servicio está activo, pendiente o desactivado para la instalación y cuándo
recibió HA el dato. La lectura caduca a los cinco minutos. Gestiona los
teléfonos participantes y los permisos de ubicación en la app oficial.
[Evidencia de la consulta](../validation/2026-12-04-conectame-service-status.md)

## Tiempos del panel

La rama añade **Tiempos de entrada y salida** al panel y **Consultar tiempos del
panel** a la ficha del dispositivo de la instalación. La consulta es explícita;
abrir una ficha o actualizar la vista no consulta estos ajustes a Verisure.
Los cuatro selectores de FAST/FSW y los dos de cada modo de un panel particionado
compatible utilizan segundos y las opciones permitidas. Los modos particionados
aparecen después de identificarlos mediante una lectura.

Antes de editar hace falta una lectura vigente con todos los tiempos del recurso
conocidos. El cambio comprueba de nuevo los valores actuales, se detiene si han
cambiado y verifica el guardado con otra lectura. No se repite automáticamente
tras un error. A los cinco minutos caduca la observación actual; el historial
conserva su fecha. Cambiar un modo no actualiza la fecha de otros modos.
Los permisos de Gestión y de automatización siguen siendo los mismos en ambas
superficies. Esta ampliación todavía no está desplegada ni validada en escritura
en la instalación doméstica; el panel particionado sigue pendiente de hardware.

## Señal Wi-Fi del panel

Cuando el sondeo de Home Assistant confirma que el panel está conectado
por Wi-Fi, **Abrir señal Wi-Fi del panel Verisure** en la ficha de la
instalación lleva a la misma sección del panel. Pulsa **Medir señal Wi-Fi**.
Verisure informa de un nivel del **1 al 4**, de una desconexión o de una
medición sin nivel confirmado. El resultado se oculta a los cinco minutos.
[Evidencia de validación](../validation/2026-12-04-wifi-signal.md)

## Wi-Fi privado

La rama añade **Consultar red Wi-Fi** y **Cambiar red Wi-Fi** al panel cuando la
instalación los permite. El enlace de configuración de la ficha de instalación
abre ese mismo panel con la entrada seleccionada. También puedes abrir
**Reconfigurar** y elegir la consulta o el cambio admitido. Se conserva el acceso
nativo a las opciones de la integración.

La consulta es expresa y muestra el nombre de red en un formulario privado; no
crea una entidad de SSID ni acredita la calidad de la conexión. El cambio usa
entrada manual de una red WPA2 y un campo de contraseña privado. Confirma la
interrupción de conectividad antes de guardar. La integración anuncia éxito
cuando Verisure confirma la operación y la lectura posterior coincide.

Los formularios caducan a los cinco minutos. Cambiar la sesión o intentar otro
cambio de Wi-Fi invalida los anteriores; un intento sin confirmar también los
invalida. Vuelve a abrir un formulario para revisar y confirmar el cambio. Ante
un resultado incierto, consulta primero la red actual. No se repite el envío.
Cerrar el formulario no deshace una operación ya enviada.

Los otros controles y el selector de instalación quedan bloqueados mientras el
formulario privado está abierto. Un enlace hacia otra entrada espera a que lo
cierres. Se borran los campos al enviar, cerrar o desconectar el panel. Las
contraseñas no aparecen en entidades, atributos, opciones ni el catálogo.
Esta entrega sigue pendiente de despliegue y validación doméstica de escritura;
no se ha cambiado la red de la alarma en esta campaña.

## Automatizaciones y scripts

Con **Gestión de la instalación** habilitada, las automatizaciones pueden usar
las consultas admitidas para esa instalación. Las consultas necesitan una
variable de respuesta, por ejemplo:

```yaml
sequence:
  - action: my_verisure.get_entry_exit_delays
    data:
      config_entry_id: YOUR_CONFIG_ENTRY_ID
    response_variable: verisure_delays
```

Para permitir un cambio automático, selecciónalo expresamente en **Acciones
permitidas para automatizaciones**, dentro de las opciones de la entrada. La
selección empieza vacía y se guarda por instalación. Cada acción sigue
comprobando el recurso, el rol del propietario, las capacidades y la confirmación
del proveedor. Los scripts con un contexto hijo también usan esta selección,
aunque hereden el usuario administrador que los inició. Las llamadas directas
de un administrador conservan sus permisos interactivos.

La conexión Wi-Fi se completa en **Reconfigurar**. Las fases privadas de SMS
también están disponibles en el panel de la rama de desarrollo.
Si una automatización recibe un desafío SMS, termina sin enviar el mensaje ni
confirmar el cambio. Cuando se solicita una respuesta, devuelve:

```json
{
  "outcome": "intervention_required",
  "reason": "sms_verification_required",
  "action": "rename_key"
}
```

Sin variable de respuesta, un desafío produce un error de intervención
requerida y detiene esa acción del script. Abre un nuevo flujo privado en
**Reconfigurar** para completar el cambio. Desmarcar una acción revoca su
permiso automático; desactivar Gestión bloquea todas estas consultas y cambios.
La admisión vuelve a comprobarse después de la autenticación y antes de enviar
la operación al adaptador del proveedor. Una operación remota que ya se envió
conserva sus reglas de confirmación y recuperación.

## Acciones disponibles

| Función | Acción | Disponibilidad |
|---|---|---|
| Nombre remoto | `my_verisure.rename_device` | Dispositivo activo en un panel FAST o FSW con servicio de gestión. El nombre admite de 1 a 11 letras ASCII, números o espacios. Se publica tras la confirmación y se reconcilia con el inventario posterior. |
| Modos del sensor | `my_verisure.get_sensor_modes`, `my_verisure.set_sensor_modes` | Contactos y fotodetectores admitidos. Parcial día y parcial noche son independientes. Total es fijo. Una lectura puede devolver `null` si la respuesta de Verisure deja el valor indeterminado. |
| Timbre | `my_verisure.set_device_chime` | Contactos ShockSensor admitidos. El sonido depende también de la campana física del panel. |
| Tiempos de entrada y salida | `my_verisure.get_entry_exit_delays`, `my_verisure.set_entry_exit_delays`, `my_verisure.set_partition_delays` | Lectura por modo o por partición. En FAST/FSW se editan los cuatro tiempos. En paneles particionados compatibles se elige el ID de la partición y del modo, y se indica el tiempo de entrada, salida o ambos. Consulta las opciones admitidas antes de elegir valores. |
| Wi-Fi | `my_verisure.get_wifi_configuration` | Red configurada, si el panel la devuelve. Usa **Reconfigurar** en la entrada para añadir o cambiar una red WPA2 con el SSID manual. |
| Confort y clima | `my_verisure.get_comfort`, `my_verisure.get_comfort_thresholds`, `my_verisure.set_comfort_thresholds` | Lecturas y umbrales de alertas de los dispositivos compatibles. Copia el `device_ref` de la primera acción para usar las otras dos. La previsión exterior aparece en `forecast`. |
| Contactos magnéticos | `my_verisure.get_contact_states` | Con Gestión habilitada y el servicio de estado del hogar, consulta los contactos MG/MR identificados en el inventario compatible. |
| Última revisión remota | `my_verisure.get_last_remote_revision` | Consulta la fecha de la última revisión remota en instalaciones compatibles con Gestión y el servicio de estado del sistema. |
| Llaves y mandos | `my_verisure.list_keys`, `my_verisure.rename_key` | Alias, tipo, activación y seguimiento cuando el proveedor los devuelve. Puedes cambiar el alias en FAST/FSW si la llave o mando tiene `key_ref` y `alias_max_length`. |
| Usuarios y permisos | `my_verisure.list_installation_users` | En paneles particionados compatibles, consulta alias, rol, acceso a la app, existencia de PIN y permisos por partición y modo cuando están disponibles. |
| Mantenimientos | `my_verisure.list_maintenance`, `my_verisure.list_maintenance_history`, `my_verisure.list_maintenance_slots`, `my_verisure.schedule_maintenance`, `my_verisure.cancel_maintenance` | Citas, historial y disponibilidad según servicio. Para gestionar una visita técnica, usa la referencia que devuelve el listado. Reservar o cancelar requiere confirmación. |
| Sustitución de pilas | `my_verisure.list_battery_replacements`, `my_verisure.get_battery_delivery`, `my_verisure.get_battery_delivery_history` | Tareas, días restantes e instrucciones disponibles. Cuando un caso devuelve `case_ref`, puedes consultar el transportista, la fecha prevista y los estados de entrega publicados. |
| Rutinas | `my_verisure.list_routines`, `my_verisure.activate_smart_routine`, `my_verisure.set_program_active`, `my_verisure.edit_program`, `my_verisure.create_program`, `my_verisure.delete_program`, `my_verisure.set_routine_notifications`, `my_verisure.create_reminder`, `my_verisure.rename_reminder`, `my_verisure.set_reminder_active`, `my_verisure.set_reminder_schedule`, `my_verisure.delete_reminder` | Selecciona Smart Routines, rutinas legacy, Conéctame o programas de cerradura. En rutinas legacy, `only_failures` ajusta los avisos globales y el listado devuelve `notify_only_failures` si Verisure publica su valor. |

Para renombrar una llave o mando, abre **Reconfigurar → Renombrar una llave o
mando** en la entrada de My Verisure. Selecciona la llave e introduce el alias
nuevo. Si Verisure exige un SMS, selecciona el teléfono enmascarado y escribe
el código de seis dígitos en el mismo flujo. La verificación caduca a los cinco
minutos. La integración vuelve a leer la lista para comprobar el alias, la
activación, el usuario y el seguimiento.

Puedes usar la acción `rename_key` con el `key_ref` devuelto por `list_keys`
cuando Verisure permite guardar sin SMS. Si la acción indica que requiere un
SMS, abre **Reconfigurar**. Cuando un panel FAST/FSW identifica una llave
activa sólo por su posición, la referencia incluye el alias actual. Vuelve a
ejecutar `list_keys` después de un cambio para obtener la referencia actualizada.

### Llavero y fichas individuales

En la barra lateral, abre **My Verisure**, elige la instalación y pulsa
**Llavero → Consultar llaves y mandos**. Aparecen el nombre, la activación,
el seguimiento y los avisos comunicados por Verisure. La primera consulta
crea el dispositivo **Llavero** y una ficha hija por llave o mando que pueda
identificarse de forma inequívoca. Entra en cada ficha desde el Llavero del
panel o desde **Ajustes → Dispositivos y servicios → My Verisure → Dispositivos**.
La consulta requiere Gestión de la instalación, permisos de propietario y un
panel FAST/FSW o particionado compatible con el servicio de llaves.

En FAST/FSW, pulsa **Nombre en Verisure** junto a la llave en el panel o desde su ficha.
Desde la ficha, abre el enlace que aparece en las notificaciones de HA y pulsa
**Nombre en Verisure** en el panel. El editor verifica a qué llave corresponde
la ficha, muestra su nombre actual y solicita confirmación. Si Verisure exige
SMS, sigue el paso de teléfono y código del mismo formulario. El nombre que
edites con el icono del lápiz de HA se guarda como nombre local de la ficha.

En paneles particionados compatibles, **Activación en Verisure** abre la misma
revisión desde el Llavero y desde la ficha de una llave elegible. El formulario
muestra si vas a activar o desactivar la llave y pide confirmación. Si Verisure
solicita un SMS, elige el teléfono enmascarado y espera a que aparezca el campo
privado. Después del cambio, consulta el Llavero para ver el estado actualizado.
Si el resultado queda sin confirmar, comprueba el estado antes de repetir. La
activación de llaves FAST/FSW requiere que Verisure permita reconocer la misma
llave una vez desactivada. En las pruebas de esta rama,
un paso de seguimiento posterior a la activación puede pedir su propio SMS.
El formulario identifica el paso pendiente y vuelve a pedir el teléfono
enmascarado. Si el seguimiento queda sin confirmar, comprueba el estado de la
llave antes de repetir el cambio.

En un panel particionado compatible, **Asignar llave en Verisure** abre la
misma revisión desde el Llavero y la ficha de una llave elegible. Elige un usuario
con un hueco libre y revisa quién tiene la llave y quién la recibirá antes de
confirmar. Si Verisure solicita un SMS, el campo privado aparece cuando se
confirma el envío. El resultado se comprueba con una lectura nueva de las llaves
y los usuarios. La asignación conserva el estado de activación de la llave.

En FAST/FSW, **Actividad de la llave en Verisure** abre la consulta privada del
último mes para una llave activa con seguimiento habilitado y acceso al historial.
Puedes abrirla desde el Llavero o desde la ficha de la llave. La página muestra
los eventos atribuidos a esa llave y avisa si hay filas sin atribución. Usa
**Página siguiente** para consultar más resultados.

En un panel particionado compatible, **Seguimiento y avisos de la llave**
permite editar el correo y las notificaciones push de una llave activa,
asignada y con el seguimiento habilitado. Puedes abrir el formulario desde el
Llavero y desde la ficha de la llave. Si Verisure solicita un SMS, selecciona un
teléfono enmascarado y espera a que se confirme el envío. El guardado correcto
se comprueba con una lectura nueva. FAST/FSW muestra los tres estados
disponibles. Su edición está pendiente de validar la variante de guardado para
la instalación.

### Cuentas secundarias en FAST y FSW

En el panel de **My Verisure**, elige la instalación y pulsa **Consultar
cuentas secundarias**. También puedes pulsar **Abrir cuentas secundarias de
Verisure** en la ficha de la instalación y seguir el enlace de la notificación.
Hace falta Gestión habilitada, un administrador de HA y la cuenta propietaria
de Verisure.

Verás los nombres de inicio de sesión vinculados a la instalación. Si faltan
datos para vincular alguna cuenta, el panel indica cuántas omitió. Pulsa
**Ocultar cuentas secundarias** para cerrar la vista. Las cuentas se ocultan
también al cambiar de instalación, perder acceso o caducar la consulta.
Si Verisure pide verificación, continúa en la app oficial.

### Usuarios y permisos en paneles particionados

En un panel compatible, abre **Usuarios de la instalación Verisure** desde
la ficha de la instalación o desde el panel de My Verisure. Pulsa
**Consultar usuarios de la instalación** y abre un usuario para ver su rol,
acceso a la app, presencia de PIN y permisos para conectar y desconectar cada
modo. La vista usa los nombres de particiones y modos que HA haya leído
recientemente. Si faltan, muestra el identificador que devolvió Verisure.
La consulta caduca a los cinco minutos.

Para cambiar el nombre de un aviso de Conéctame, ejecuta `list_routines` con
la fuente `protect_me`. Si el aviso devuelve `reminder_ref`, úsala en
`rename_reminder` con el nombre deseado. Incluye también su `reminder_state`
como `expected` para rechazar cambios hechos desde otra app desde esa lectura.
La respuesta devuelve el nuevo `reminder_state`. La acción comprueba después
el nombre, el horario, la condición y el estado del aviso. Un aviso con estado
especial o incompleto no ofrece renombrado; revisa ese estado en la app oficial.

En las visitas técnicas, `list_maintenance` devuelve `revision` cuando la cita
tiene una identidad única, no está suspendida y sus datos permiten gestionarla.
Pásala como `expected_revision` a la consulta de horarios, reserva o cancelación
para detectar cambios desde la lectura anterior. Si la visita cambió, vuelve a
consultarla y revisa la nueva información antes de confirmar. Esta referencia es
opcional para mantener la compatibilidad con las acciones existentes; no bloquea
cambios simultáneos en Verisure. La integración confirma una reserva o cancelación
con una lectura posterior. La disponibilidad de un horario no reserva una cita.

La comparación de `expected` usa una lectura nueva antes de guardar. El proveedor
no ofrece aquí una condición de versión atómica verificada: un cambio externo
entre esa lectura y el guardado sigue siendo un límite. La lectura posterior
comprueba el resultado.

Al cambiar los avisos globales con `set_routine_notifications`, puedes incluir
el último `notify_only_failures` observado como `expected`. Si ha cambiado,
la acción termina sin guardar y debes consultar el valor actual. Esa preferencia
regula los avisos del proveedor y conserva la activación y los horarios.

El seguimiento de pilas y las instrucciones son consultas. El procedimiento
físico, desde abrir el detector hasta validar la sustitución, se completa en
la app oficial. Cambiar los avisos globales deja intactos los horarios y el
estado de las rutinas.

La rama de desarrollo añade **Rutinas y avisos** al panel de My Verisure y un
botón de consulta por familia autorizada en la ficha de la instalación. El enlace
de la ficha abre ese mismo panel. Cada consulta conserva su propia fecha y caduca
a los cinco minutos; la lista vacía, el estado desconocido y «Desactivado» se
muestran de forma distinta. Los horarios pertenecen a Verisure: la zona horaria
y la próxima ejecución todavía no se han verificado.

Para activar una Smart Routine de **Día** o **Noche** ya configurada, abre
**Revisar Smart Routines** en la ficha de instalación o consulta **Smart
Routines** en el panel. Si el grupo está inactivo y Verisure informa todos
los horarios y permisos necesarios, aparece **Activar grupo**. Revisa las
acciones de todo el grupo y confirma. Verisure ejecutará esos horarios.
HA comprueba el estado del grupo con una nueva lectura.

Si una automatización necesita activar ese grupo, habilita **Activación de
Smart Routines** en las opciones. Usa `activation.routine_ref` como `routine_ref`
y `activation.routine_state` como `expected` de una consulta actual. Un desafío
devuelve intervención requerida. [Evidencia de activación de Smart Routines](../validation/2026-12-03-smart-routine-activation.md)

Para activar o desactivar un programa semanal de armado parcial de día,
parcial de noche o perimetral en FAST o FSW, abre **Gestionar programas
semanales** en la ficha de instalación o consulta **Rutinas del panel**.
Revisa el horario y confirma el cambio. HA comprueba el estado con una nueva
lectura. Si quieres usarlo en una automatización, habilita **Activación de
programas semanales** en las opciones. Pasa `program_ref`, `program_state`
como `expected` y el valor deseado de `active`. Consulta de nuevo antes
de otro cambio. [Evidencia de activación de programas](../validation/2026-12-03-legacy-program-activation.md)

En esa misma fila, **Editar programa** permite cambiar el nombre, la hora, los
días de la semana y las fechas de vigencia. Deja vacía la fecha final si el
programa es indefinido. El editor conserva la acción de alarma y su estado de
activación. Para automatizar un cambio, habilita **Nombre y horario de
programas semanales**. Usa `edit_program` con `program_ref` y `program_state`
como `expected` de la misma lectura. Envía el nombre y la definición completa,
con `end_date: null` en YAML para un programa indefinido.
[Evidencia de edición de programas](../validation/2026-12-03-legacy-program-edit.md)

En **Rutinas del panel**, **Nuevo programa semanal** ofrece los modos de
armado parcial y perimetral que Verisure comunica para la instalación.
Para el alta, elige una fecha de inicio igual o posterior a hoy que coincida
con uno de los días marcados. Verisure puede dejar activado el programa al
crearlo. HA muestra el estado que devuelve la lectura posterior.
**Eliminar programa** confirma la baja definitiva de la fila seleccionada.

Para automatizar el alta, habilita **Creación de programas semanales** y usa
`program_roster.state` como `expected`, junto con uno de sus `actions` como
`mode` y la definición completa. Para la baja, habilita **Eliminación de
programas semanales** y aporta `program_ref`, `program_state` como
`expected` y `program_roster.state` como `roster`, todos de la misma lectura.
[Evidencia de altas y bajas de programas](../validation/2026-12-03-legacy-program-membership.md)

Si tu instalación tiene **Programación de larga duración**, abre esa sección
en My Verisure o desde **Abrir programación de larga duración** en la ficha
de la instalación. Pulsa **Consultar programación** para ver el inicio, el
fin y los modos previstos que comunica Verisure. La ficha y el catálogo
conservan únicamente el acceso. Los horarios se muestran en la vista privada
durante un máximo de cinco minutos y se pueden ocultar antes.
[Evidencia de la consulta de larga duración](../validation/2026-12-03-long-term-schedule-read.md)

En una instalación con **Planes de actuación**, puedes abrir esa sección desde
el panel de My Verisure o desde **Abrir planes de actuación** en la ficha de
la instalación. Pulsa **Consultar resumen de planes** para ver si Verisure
informa del plan general y del plan de vacaciones. Si hay detalles de vacaciones,
verás el ajuste guardado y las fechas y horas comunicadas. Para que aparezca
el acceso, necesitas Gestión de la instalación habilitada, una cuenta Verisure
propietaria y un usuario administrador de Home Assistant. El resumen se borra
al ocultarlo o tras cinco minutos. Los contactos y sus ajustes se gestionan
en la app oficial. [Evidencia de la consulta](../validation/2026-12-04-action-plan-overview.md)

En **Datos de contacto de la instalación**, pulsa **Consultar verificación e
idioma**. Verás el estado de verificación del correo electrónico y del teléfono
por separado. La consulta solo pide los estados, el idioma y sus opciones. Si
Verisure indica que algún canal requiere verificación, complétala en la app
oficial. Desde la ficha de la instalación, **Abrir datos de contacto de la
instalación** lleva a esta misma vista.
[Evidencia de los estados de contacto](../validation/2026-12-04-contact-channel-status.md)

En **Idioma de contacto**, elige una opción de Verisure y pulsa **Confirmar
cambio de idioma de contacto**. HA vuelve a consultar a Verisure para confirmar
el idioma que usará para comunicarse sobre esa instalación. Si Verisure pide
verificar el acceso, continúa en la app oficial y consulta el idioma antes de
repetir el cambio. La revisión caduca a los cinco minutos.
[Evidencia del cambio de idioma](../validation/2026-12-04-contact-language.md)

Tras consultar las rutinas del panel, el interruptor de configuración y los
botones del panel permiten cambiar la preferencia de avisos si su valor está
confirmado. En los avisos ordinarios de Conéctame puedes editar el nombre o el
horario, y activar o desactivar el aviso con confirmación explícita. En la ficha de
la instalación, **Gestionar avisos de Conéctame** envía a las notificaciones
de HA un enlace a esa misma sección.
Revisa el estado, la condición y el horario antes de guardar. HA realiza
una nueva lectura para verificar el cambio. Si falta consentimiento o
Verisure exige verificación, revisa el aviso en la app oficial. Consulta
de nuevo el listado para preparar otra edición.

Para dar de alta un aviso ordinario, consulta **Avisos de Conéctame** y abre
**Nuevo aviso**. Ponle un nombre y elige qué modo de alarma debe comprobar.
El aviso se emite si la alarma está en un modo distinto al elegido. Marca la hora
y los días. La fecha de inicio debe ser hoy o posterior en la zona horaria de HA
y coincidir con uno de los días marcados. Cuando confirmes el alta, HA releerá
la lista y mostrará el aviso nuevo y su estado de activación si puede verificarlo.
Si el resultado queda sin confirmar, consulta de nuevo la lista antes de intentar
otra alta.

Para eliminar un aviso, consulta **Avisos de Conéctame** y abre **Eliminar aviso**
en el aviso que quieres borrar. Revisa su nombre, horario, condición y los
cambios puntuales que muestra el formulario. Confirma la eliminación definitiva.
HA relee la lista y confirma el resultado si falta el aviso elegido y siguen
presentes los demás avisos de la lectura anterior. Si el resultado queda sin
confirmar, vuelve a consultar la lista antes de continuar.

En **Editar horario**, elige la fecha de inicio, la hora y al menos un día
de la semana. Deja vacía la fecha final si quieres que el aviso siga vigente
indefinidamente. Si indicas una fecha final, debe ser posterior al inicio.
El cambio conserva el nombre, la condición y el estado de activación.

Para una automatización, habilita **Activación de un aviso de Conéctame**
en las opciones de la integración. Usa `reminder_ref` y `reminder_state` de
una consulta actual como referencia y `expected`, junto con el valor
booleano `active` deseado. Un desafío devuelve intervención requerida.
[Evidencia de activación](../validation/2026-12-03-conectame-activation.md)

Para programar un cambio de horario desde una automatización, habilita
**Horario de un aviso de Conéctame**. Usa la misma referencia y estado de una
consulta actual. Envía `start_date` y `end_date` en formato `YYYY-MM-DD`, `time`
en `HH:MM` y `days` con siete dígitos de lunes a domingo. Usa `end_date: null`
en YAML para vigencia indefinida. [Evidencia de horarios](../validation/2026-12-03-conectame-schedule-edit.md)

Para automatizar un alta, habilita **Creación de un aviso de Conéctame**. Usa
`creation.expected` y una condición de `creation.conditions` de una consulta
actual. Envía la condición como `condition`, el nombre como `name` y los mismos
campos de horario. Un desafío devuelve intervención requerida.
[Evidencia de creación](../validation/2026-12-03-conectame-reminder-creation.md)

Para una eliminación automatizada, habilita **Eliminación de un aviso de Conéctame**.
Usa `deletion.reminder_ref` como `reminder_ref` y `deletion.expected` como
`expected`, ambos del aviso elegido en una consulta actual. Un desafío devuelve
intervención requerida. [Evidencia de eliminación](../validation/2026-12-03-conectame-reminder-deletion.md)

Estas superficies están comprobadas con HA y respuestas sintéticas; todavía no
constituyen un despliegue doméstico. La [validación de rutinas](../validation/2026-12-02-routine-surfaces.md)
separa la evidencia oficial, las pruebas y la aceptación real pendiente.

En un dispositivo FAST/FSW compatible, puedes editar **Nombre en Verisure**
en su ficha o en el panel de My Verisure. Home Assistant consulta el nombre
actual y, si lo cambia, lo comprueba con una nueva lectura. Si Verisure muestra
otro nombre desde la última lectura, comprueba el inventario antes de editar
otra vez. Puedes usar un nombre local distinto para el mismo dispositivo.

Para cambiar el Wi-Fi, abre **Reconfigurar** en la entrada de My Verisure y
elige **Conexión Wi-Fi** si aparece el menú de gestión. A continuación,
introduce el SSID y la contraseña WPA2 y confirma la operación. La contraseña
se utiliza durante ese flujo y se descarta al terminar. El panel puede perder
conexión mientras guarda la red. HA espera la confirmación y comprueba el SSID
reportado. Si el resultado queda sin confirmar, consulta la red actual antes
de repetir la operación.

Las escrituras esperan una confirmación con plazo. Si otra operación del panel
ya está en curso, vuelve a abrir la acción cuando termine. Verisure puede
pausar temporalmente las peticiones y la integración respeta esa pausa.

El registro de dispositivos funciona desde el primer inventario disponible.
Las nuevas consultas sólo se hacen al usar una acción. El despliegue y las pruebas reales de la primera versión están en el
[informe de validación](../validation/2026-12-01-installation-management-ha.md).
Tiempos por partición, umbrales y las nuevas acciones de usuarios, renombrado de
recordatorios e historial de envíos se han comprobado con respuestas simuladas. El soporte real
puede variar por panel, cuenta y servicio habilitado. Consulta los [SDDs de gestión](../../specs/CATALOG.md)
para ver los flujos que todavía están en investigación.

## Actividad y buzón privados en la rama de desarrollo

El panel incorpora consultas explícitas de **Actividad**, **Buzón de alarmas**,
**Buzón de eventos** y **Contadores del buzón** cuando el propietario tiene el
servicio habilitado. La ficha de la instalación ofrece los mismos botones de
lectura. **Abrir historial de actividad de Verisure** abre los filtros y las
lecturas del panel, sin iniciar una consulta.
Los cuerpos y los usuarios no se guardan en los estados de las entidades ni en
los diagnósticos. Las lecturas históricas no generan avisos en vivo.

Actividad consulta hasta 30 registros por página. Puedes elegir fechas del
proveedor y grupos de eventos; sin fechas se usa su filtro del último mes.
La actividad de la instalación y de cada llave muestra una descripción junto
al código cuando se conoce su significado. Los códigos sin descripción se
muestran tal como los informa Verisure.
La zona horaria efectiva sigue sin verificar. **Consultar página siguiente**
continúa la misma consulta actual, elimina solapamientos identificables y conserva
la fecha de recepción de cada página. La colección se limita a 200 registros o
20 páginas; una nueva consulta con filtros empieza otra colección.

En una consulta vigente con resultados, **Descargar CSV (hasta 300 eventos)**
inicia una sola consulta con las mismas fechas y grupos de la lectura de
Actividad. El fichero incluye fecha, alias, dispositivo, usuario y origen
cuando Verisure los informa.

Consultar un mensaje conserva su estado leído o sin leer. **Noticias** depende
del transporte nativo de la app oficial; los contadores publicados no equivalen
a todo el buzón. «Desconocido», cero y una lista vacía se muestran por separado.
El cuerpo se muestra como texto literal. En un evento de Actividad compatible,
**Ver foto del evento** abre la imagen guardada junto al registro.
**Ocultar foto del evento** la retira. Cambiar de vista, perder el permiso o
caducar la página retira también la foto. Abrir la foto histórica no activa la
cámara.
Si tu instalación dispone del servicio, **Ver foto con detecciones** muestra
los recuadros y las categorías que Verisure informa para esa foto. Si la
consulta de detecciones falla, la foto sigue disponible mientras tengas permiso
y la página siga vigente.

En la ficha de la instalación, **Estado de lectura del buzón** abre el mismo
buzón privado que ves en el panel. Consulta una página y elige **Marcar como
leído** o **Marcar como no leído** en un aviso elegible. El formulario muestra
qué aviso vas a cambiar y pide confirmación. Si Verisure solicita un SMS, el
campo privado aparece tras confirmar el envío al teléfono elegido. Una nueva
lectura verifica el cambio. Si Verisure acepta el guardado y su lectura queda
pendiente, consulta el aviso antes de repetir.

La navegación caduca a los cinco minutos. Un fallo conserva la última lectura
con su fecha, sin repetir la petición. Al cambiar de instalación o cerrar el
panel se descartan los borradores. Si una consulta exige verificación, continúa
en la app oficial. Estas superficies se han validado con HA y datos sintéticos;
su [aceptación doméstica](../validation/2026-12-03-private-history-surfaces.md)
todavía está pendiente. Las acciones `list_activity`, `list_inbox` y
`get_inbox_counts` devuelven datos privados como respuesta administrativa.

### Historial de incidencias

Si tu instalación tiene **Notificaciones inteligentes**, un administrador de HA
puede abrir **My Verisure → Historial de incidencias de Verisure** con
**Gestión de la instalación** habilitada y la cuenta propietaria de Verisure.
En la ficha de la instalación, **Abrir historial de incidencias de Verisure**
envía un enlace de HA a esa misma sección.

Pulsa **Consultar incidencias** para ver la fecha en UTC y el estado que informa
Verisure. En una fila compatible, **Consultar detalle** muestra la secuencia
de sucesos con su fecha en UTC. Según el suceso, también muestra el tipo de
credencial o dispositivo, si hubo retardo de entrada, la posición del contacto
en el plan de acción o el canal de verificación. Si un suceso incluye imágenes compatibles,
**Ver fotos históricas** abre su galería en el detalle. Con el permiso
correspondiente, **Ver fotos con detecciones** muestra los recuadros que
Verisure informa para cada imagen. **Ocultar fotos**
cierra la galería. Pulsa **Ocultar detalle** para volver al
listado. Los resultados desaparecen al pulsar **Ocultar incidencias**, cambiar
de instalación o pasados cinco minutos. Si caduca la selección, vuelve a
consultar el historial. Estas consultas se han validado con datos sintéticos.
Queda pendiente comprobarlas en una instalación con el servicio habilitado.

**Estado según el detalle** resume el resultado que indican los sucesos de
la incidencia. Por ejemplo, si Verisure confirmó una intrusión y luego cerró
la incidencia, el detalle muestra ambos datos. La lista muestra el estado
abierto o cerrado de su propia consulta.

En una incidencia compatible, **Descargar informe de ocupación** solicita el
PDF a Verisure y lo envía a las descargas del navegador. La opción aparece en
el detalle cuando Verisure informa de un caso de ocupación. Se aplica el mismo
permiso y caducidad que al detalle.

[Evidencia del historial](../validation/2026-12-03-incident-history.md)
[Evidencia del detalle](../validation/2026-12-03-incident-detail.md)
[Evidencia del contexto de los sucesos](../validation/2026-12-04-incident-event-context.md)
[Evidencia del estado informado en el detalle](../validation/2026-12-04-incident-reported-status.md)
[Evidencia de fotos históricas](../validation/2026-12-03-incident-photos.md)
[Evidencia de detecciones en incidencias](../validation/2026-12-04-incident-detections.md)
[Evidencia del informe de ocupación](../validation/2026-12-04-incident-occupancy-report.md)

## Confort y previsión en la rama de desarrollo

Usa **Consultar Confort y clima** en el panel de My Verisure. En la ficha de la
instalación, **Abrir Confort y clima** lleva al mismo apartado. Ambos requieren
Gestión de la instalación, permisos de propietario en Verisure y acceso de
administrador en HA. Abrir la vista no inicia la consulta. Los sensores y el clima exterior se muestran
por separado, con temperatura en °C y humedad en %. «Sin datos» no equivale a
cero y una lista de sensores vacía no se confunde con un inventario no informado.
La hora corresponde a la recepción de la consulta; no acredita la hora de
medición del sensor. A los cinco minutos, o si falla una nueva lectura, los
datos anteriores quedan en una última consulta fechada, sin reintento automático.
Estas tarjetas tienen validación sintética y todavía no están instaladas en casa.

Si Verisure devuelve un sensor interior compatible, **Consultar umbrales de
alerta** abre sus cuatro valores actuales. Introduce los nuevos límites y
pulsa **Guardar umbrales de alerta**. HA comprueba los valores anteriores y
vuelve a consultar a Verisure antes de confirmar el guardado. La revisión
caduca a los cinco minutos. Si la nueva lectura detecta un cambio o el guardado
queda sin confirmar, abre una revisión nueva.

## Contactos magnéticos en la rama de desarrollo

Elige **Consultar contactos magnéticos** en el panel de My Verisure o en la
ficha del contacto en **Ajustes → Dispositivos y servicios → My Verisure**.
El botón también está disponible en la ficha de la instalación compatible.
Una sola consulta actualiza los contactos admitidos. Cada ficha tiene un
diagnóstico de apertura y el panel muestra **Abierto**, **Cerrado** o
**Desconocido**. La fecha informada por Verisure y la hora de recepción en HA
aparecen por separado.

El resultado es actual durante cinco minutos. Si falla la consulta, se pierde
el permiso o caduca el resultado, el estado vuelve a desconocido. Si Verisure
pide una verificación, el resultado de la acción indica que requiere
intervención. La rama tiene validación sintética con HA y Chrome.
[Prueba de contactos magnéticos](../validation/2026-12-03-magnetic-contact-state.md)

## Última revisión remota en la rama de desarrollo

Pulsa **Consultar última revisión remota** en el panel o en la ficha de la
instalación en **Ajustes → Dispositivos y servicios → My Verisure**. La fecha
comunicada por Verisure y la hora de recepción de la consulta en HA se muestran
por separado. Una respuesta sin fecha aparece como desconocida y la
observación actual caduca a los cinco minutos.

Con una fecha reciente disponible, pulsa **Descargar informe de revisión** en
el panel. El botón **Abrir informe de revisión remota** de la ficha crea un
aviso con un enlace a ese mismo control. El PDF se descarga en el navegador.
Si Verisure pide verificar el acceso al informe, continúa en la app oficial.
[Validación de la revisión remota](../validation/2026-12-03-last-remote-revision.md)

## Facturas de Verisure en la rama de desarrollo

En la ficha de la instalación, **Abrir facturas de Verisure** abre la misma
sección que el panel. Pulsa **Consultar facturas** y luego **Descargar PDF**
junto a la fecha de la factura. La lista requiere Gestión de la instalación,
el servicio de facturas activo, acceso de propietario en Verisure y permiso
de administrador en HA. La selección caduca a los cinco minutos. Si Verisure
pide verificar el acceso, la pantalla te dirige a la app oficial.
[Evidencia de validación](../validation/2026-12-04-private-invoices.md)

### Contrato de instalación de Verisure

Si tu instalación ofrece el proveedor VDoc, **Abrir contrato de instalación
de Verisure** en su ficha abre la sección del panel. Pulsa **Descargar contrato
en PDF**. Si Verisure solicita un SMS, selecciona el teléfono enmascarado,
pulsa **Enviar SMS** e introduce el código en el campo privado. **Verificar y
descargar** aplica el código a esa consulta. La verificación caduca a los
cinco minutos. Para una instalación con otro proveedor o una verificación
de dispositivo, consulta **Mi contrato** en la app oficial.
[Evidencia de validación](../validation/2026-12-04-vdoc-contract.md)

## Palabras clave privadas en la rama de desarrollo

El panel y **Reconfigurar → Palabras clave privadas** ofrecen la misma consulta
y el cambio de una palabra si la cuenta propietaria tiene el servicio disponible.
Hace falta una sesión de administrador de HA y Gestión habilitada. Abrir el menú
no consulta palabras; elige expresamente consultar o cambiar. Los valores solo
aparecen en el formulario privado y no se guardan en entidades, opciones ni
acciones ordinarias. **Ocultar y cerrar** descarta la consulta.

Para un cambio, elige la palabra, introduce y repite de 2 a 20 letras sin acentos
y confirma. Verisure puede pedir SMS distintos para la consulta inicial, la
comprobación previa, el cambio y su lectura posterior. Elige un teléfono
enmascarado; el campo privado del código aparece tras confirmar el envío.
Si una lectura previa necesita otro SMS, se descarta el código del cambio que
habías introducido. El formulario indica cuándo introducirlo de nuevo.

Solo se muestra el resultado verificado después de una lectura nueva que
confirme la palabra y conserve las otras. Si se aceptó la escritura pero no
se pudo comprobar, consulta el resultado antes de repetir: no se reenvía el
cambio automáticamente. Los formularios caducan a los cinco minutos; cancelar,
cerrar el panel o perder permisos invalida su alcance. Las palabras y los
códigos nunca se solicitan desde automatizaciones.

Estas superficies tienen [validación sintética con HA y Chrome](../validation/2026-12-03-private-codeword-forms.md).
La aceptación doméstica de palabras clave y la concurrencia de desafíos del
proveedor siguen pendientes. Los cambios de PIN, contraseña y confianza de
terminales tienen sus propias condiciones de aceptación.

### Recuperar el acceso después de cambiar la contraseña

Tras cambiar la contraseña en Verisure, pulsa **Actualizar contraseña en Home
Assistant** desde el panel de My Verisure o la ficha de la instalación. Abre
**Ajustes → Reparaciones** y elige la reautenticación de esa instalación.
Introduce la contraseña de la cuenta vinculada. Si Verisure solicita SMS,
elige el teléfono enmascarado y espera a que se confirme el envío. El código
se introduce en un campo privado. Home Assistant comprueba que la nueva
sesión da acceso a la instalación antes de guardar la contraseña local.
[Evidencia](../validation/2026-12-04-credential-recovery.md)


### Consulta privada de usuarios y PIN

En instalaciones propietarias con un panel particionado compatible, abre
**Usuarios y PIN privados** desde el panel de My Verisure o desde
**Reconfigurar → Gestión de la instalación**. La apertura del menú no consulta
Verisure. Elige consultar y selecciona el usuario numerado; los números permiten
distinguir alias repetidos. Se muestran el alias, el rol, la presencia de PIN,
el acceso a la app y el número de dispositivos de acceso asignados. Los valores
no disponibles permanecen separados de «No» y cero. No se puede leer el PIN guardado.

Verisure puede pedir un SMS para esa consulta. Elige un destino enmascarado y
solicita el envío; el campo privado de código aparece cuando Verisure confirma
el envío. Cierra la consulta para ocultar los datos. El formulario caduca a los
cinco minutos y el servidor descarta sus datos al cerrar, perder el alcance o
descargar la integración. Los cambios de PIN no están habilitados actualmente.
La [validación sintética](../validation/2026-12-03-private-user-pin-forms.md)
distingue esta consulta del flujo de cambio preparado y de su aceptación real.

## Consulta privada de terminales

Con Gestión de la instalación habilitada y el servicio disponible, abre
**Terminales privados → Consultar terminales** desde Reconfigurar o desde el panel.
Elige un terminal por su número; se conservan los alias duplicados y los datos
desconocidos. El estado y las fechas comunicados no confirman por sí solos la
vigencia de la autorización. Cierra la consulta para ocultarlos; también caduca
a los cinco minutos o al perder los permisos.

Si Verisure pide SMS, elige un teléfono enmascarado y solicita el envío. El campo
privado de código aparece después de que Verisure lo confirme. Si exige prueba
nativa o biométrica, continúa en la app oficial. Esta consulta no autoriza,
renombra ni elimina terminales. La aceptación en tu cuenta y el despliegue de
esta entrega se registran por separado de las pruebas sintéticas.

### Visitas técnicas privadas

Abre **Reconfigurar → Visitas técnicas privadas → Consultar visitas**, o usa
**Consultar visitas** en el panel. Selecciona una visita por su número local.
Los datos desconocidos y los que Verisure no devuelve se mantienen separados.
Para gestionar la visita hacen falta el servicio y los datos admitidos; si no
están disponibles, puedes consultar y cerrar la vista.

Consulta horarios, elige una oferta y revisa el cambio antes de marcar la
confirmación. Para cancelar, selecciona el motivo y confirma en la revisión.
Consultar o elegir un horario no reserva una cita. La integración vuelve a
comprobar la visita y la oferta antes de guardar y lee el resultado después.
Si la visita cambió, consulta la información actual antes de volver a confirmar.

Si Verisure exige SMS, elige el teléfono enmascarado y solicita el envío. El
campo de código solo aparece tras su confirmación. Si una lectura previa al
reintento también exige SMS, el código introducido se descarta. Después de
confirmar ese nuevo envío, aparecen dos campos privados: el código de la
lectura actual y el del guardado original. Debes volver a introducir cada uno
para su solicitud; no se conservan entre pasos.

Un guardado aceptado y su comprobación son resultados distintos. Si la
comprobación necesita otro SMS o no termina, no repitas el cambio: consulta las
visitas o comprueba el resultado en la app oficial. La verificación nativa se
continúa en la app oficial. Los datos se ocultan al cerrar, perder permisos,
descargar la entrada o caducar el plazo original de cinco minutos.

Las automatizaciones admitidas siguen usando las acciones sin SMS. Un desafío
termina con `intervention_required` y no envía ningún mensaje ni reintenta la
operación. `reason` distingue SMS de verificación en la app oficial. Si Verisure
ya aceptó una reserva o cancelación y el desafío apareció al leer su resultado,
la respuesta añade `operation_accepted: true`; consulta el estado y no repitas
el cambio. La ausencia de ese campo no demuestra que una operación ambigua no
se aplicara.

No se crea un calendario ni se convierten la zona horaria o la unidad de
duración que Verisure no ha confirmado. La sustitución física de pilas,
los pedidos y el contacto con soporte conservan sus propios flujos y permisos.

### Historial de mantenimiento

Abre **Historial de mantenimiento de Verisure** en el panel o usa el botón de
la ficha de instalación. Pulsa **Consultar historial de mantenimiento** para
ver las visitas que Verisure comunica, con la fecha, el trabajo realizado y
el técnico cuando esos datos estén disponibles. La consulta requiere Gestión
de la instalación y acceso de propietario. **Ocultar historial de
mantenimiento** retira los datos del panel.

### Tareas de pilas privadas

Abre **Reconfigurar → Tareas de pilas privadas → Consultar tareas de pilas**, o
el botón **Consultar tareas de pilas** del panel. Requiere administración en HA,
el propietario de Verisure, Gestión de la instalación habilitada y el servicio
de pilas disponible. La consulta muestra cuántos casos se recibieron: cero y
desconocido tienen significados distintos.

Elige una tarea para ver los datos comunicados del sensor. Solo un caso
inequívoco y actualmente elegible ofrece **Consultar datos del envío** o
**Consultar historial del envío**. La integración vuelve a consultar su estado
antes de abrir el seguimiento. Los estados de un caso, una pila baja y la
protección restituida son observaciones independientes.

Si una lectura exige SMS, elige el teléfono enmascarado y pulsa **Enviar SMS**.
El campo privado aparece cuando Verisure confirma el envío. Si la comprobación
actualizada del caso también pide SMS, aparecen dos campos privados: su código
actual y el de la consulta original del envío. Vuelve a introducir ambos; no se
conserva un código entre pasos. Una verificación nativa continúa en la app
oficial y no provoca un SMS alternativo.

La vista se oculta al cerrar, perder su ámbito o caducar a los cinco minutos.
Las fechas conservan el formato del proveedor; no se infiere su zona horaria.
No se muestran direcciones, contactos, enlaces externos ni tokens de transporte.
Consultar no inicia una sustitución física ni realiza pedidos, reenvíos o
cambios de protección. Esos procesos requieren su validación específica.
