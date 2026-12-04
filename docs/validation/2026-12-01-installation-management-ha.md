# Validación en Home Assistant de la gestión de My Verisure

El 1 de diciembre se instaló el commit `c243a37` de
`feature/app-capability-implementation` en Home Assistant Core 2026.11.3.
Se comprobaron los 163 archivos con SHA‑256 y pasó `ha core check` antes del
reinicio. La versión anterior quedó guardada en la instancia. El inventario
pasó de una ficha a 22 dispositivos en total y conservó las 28 entidades.

| Comprobación | Resultado en la instancia |
|---|---|
| Llaves y mandos | La acción devolvió registros con sus campos. |
| Tiempos de entrada y salida | El panel devolvió los cuatro tiempos de la variante legacy y las opciones de edición. |
| Red Wi-Fi | La consulta devolvió el SSID. El formulario mostró el campo protegido y una confirmación desmarcada. Se cerró antes de introducir datos. |
| Confort y clima | Previsión disponible. Lista de sensores ambientales vacía. |
| Citas, tareas de sustitución de pilas y rutinas legacy | Respuestas válidas con listas vacías. |
| Modos de un contacto | La integración rechazó la consulta por su comprobación de compatibilidad. Queda por volver a comprobar el contacto con el ajuste local. |
| Historial de mantenimientos | La instalación no satisfizo la condición de servicio del historial. |

Las consultas manuales se separaron como mínimo 30 segundos. Se revisó un
tramo de los logs de Core sin errores de My Verisure ni pausas del proveedor.
La opción de gestión volvió a su estado inicial al terminar. Las notificaciones
quedaron habilitadas y el sondeo conservó el intervalo de 10 minutos. Las
pruebas no enviaron órdenes de armado ni cambiaron ajustes de Verisure.

## Continuación en el repositorio

El código posterior a la instalación incorpora edición de tiempos por
partición y límites de temperatura y humedad. Ambos flujos comprueban
el recurso vigente, evitan escrituras idénticas y vuelven a leer el valor
después de la confirmación. Se contrastaron los contratos con los módulos
oficiales del [editor de tiempos](https://customers.verisure.es/3.9.0/static/js/1140.8509fe48.chunk.js)
y [detalle de Confort](https://customers.verisure.es/3.9.0/static/js/4097.55ff46ce.chunk.js).
La consulta de pilas también incorpora los pasos escritos y el recuento no
digital. Estos cambios se prueban con respuestas simuladas. El panel instalado usa
los tiempos legacy y la consulta de Confort no devolvió un sensor ambiental.

La lectura de modos conserva sus requisitos de panel y servicio, y ahora
acepta los contactos cuyo indicador de actividad no habilita escrituras,
igual que la vista de detalle del cliente oficial. La instalación de ese
ajuste y su nueva comprobación real quedan pendientes.


## Despliegue de 5121efc

Se verificaron los 163 archivos instalados y la copia de la versión anterior.
La comprobación de Core pasó y la entrada cargó en HA Core 2026.11.3 con los
22 dispositivos y las 28 entidades. La primera consulta de modos confirmó que
el contacto avanzaba más allá de la comprobación de compatibilidad. Verisure
respondió y el lector de `5121efc` rechazó el formato de la lista de modos.
La prueba no identifica qué valor concreto provocó el rechazo.

El módulo público de [detalle del sensor](https://customers.verisure.es/3.9.0/static/js/8906.0742652a.chunk.js)
proyecta los modos presentes. El siguiente cambio aplica esa lectura sin suponer
que total llegó en la respuesta y conserva como desconocidos los valores que no
puedan establecerse. La escritura sigue exigiendo que el programa sea completo.

Pilas devolvió cero tareas digitales y cero no digitales. Confort devolvió
previsión y ningún equipo ambiental tras esperar a que el panel quedara libre.
Los umbrales de Confort se verificaron con respuestas simuladas.

La lectura de tiempos confirmó un panel legacy. Las escrituras de tiempos por
partición quedan pendientes de comprobar con un panel que ofrezca particiones.
Se mantuvo un mínimo de 30 segundos entre consultas manuales y se confirmó
el estado anterior de la opción de gestión. El tramo de logs revisado quedó
sin errores de My Verisure ni pausas del proveedor. Las pruebas no enviaron
órdenes de armado ni cambiaron ajustes de Verisure.

El trabajo posterior en el repositorio añade franjas, reserva, cambio y
cancelación de visitas técnicas. Se verificó con respuestas simuladas.
La instalación de pruebas no tenía una cita con la que probar ese flujo real.

## Despliegue de f6ee3ed

Se verificaron los 164 archivos instalados con SHA‑256 y se guardó una copia
de la versión anterior. `ha core check` pasó antes del reinicio. La entrada
volvió a cargar con 22 dispositivos y 28 entidades.

| Comprobación | Resultado en la instancia |
|---|---|
| Lectura de modos del mismo contacto | `partial_day: true`, `partial_night: true`, `total: true`. La respuesta describe la participación configurada del contacto. |
| Visitas técnicas | `list_maintenance` devolvió una lista vacía. Las acciones de franjas, reserva y cancelación figuraron en el selector de HA. No había una cita para comprobar sus resultados reales. |
| Logs de Core | El tramo revisado tenía diez entradas de My Verisure, cero errores y cero pausas de peticiones del proveedor. |
| Opciones tras la prueba | Gestión de la instalación desactivada, push habilitado y sondeo de 10 minutos. |

Las dos consultas manuales se separaron más de 30 segundos. No se enviaron
órdenes de alarma ni se modificaron ajustes de la instalación de Verisure.

## Despliegue de cb2163b

`ha core check` pasó antes de un reinicio de Core. Se comprobaron los 165
archivos activos con SHA‑256 y el respaldo de la versión anterior. La entrada
cargó con 22 dispositivos y 28 entidades.

| Comprobación | Resultado en la instancia |
|---|---|
| Llaves y mandos | La consulta devolvió seis registros. Ninguno publicó `key_ref`, así que el renombrado quedó sin prueba de escritura. |
| Avisos de rutinas | La consulta devolvió `notify_only_failures: false`. Aplicar el mismo valor devolvió `changed: false`. |
| Pilas | La consulta devolvió cero tareas digitales y cero no digitales. HA registró la acción de entrega. No había un caso con envío que permitiera comprobarla de extremo a extremo. |
| Logs y opciones | El tramo revisado tenía 14 entradas de My Verisure, cero errores y cero pausas de peticiones del proveedor. La gestión se restauró a desactivada. Push siguió habilitado y el sondeo conservó sus 10 minutos. |

Las pruebas manuales se separaron más de 30 segundos. No se enviaron órdenes
de alarma ni se cambiaron alias, preferencias ni ajustes en Verisure.

### Diagnóstico del renombrado en FAST

Una lectura de `xSKeys` en la web oficial devolvió seis registros con
`lixCu` y `serialNumber` nulos. Las seis posiciones `lix` eran distintas.
Dos estaban activas. La orden de trabajo era común y no permitía
distinguirlas por sí sola. La comprobación de `cb2163b` exigía los tres
identificadores y descartaba las dos posiciones en uso.

El ajuste de la rama permite editar los slots activos e inequívocos de ese
formato. Se valida con respuestas simuladas que reproducen la forma
observada y que incluyen cambios de alias concurrentes y posiciones
duplicadas. La consulta en la web oficial fue de sólo lectura.

## Despliegue de e541a11

`ha core check` pasó antes del reinicio. Se verificaron los 166 archivos
activos con SHA‑256 y el respaldo de `cb2163b`. La entrada cargó con 22
dispositivos y 28 entidades.

| Comprobación | Resultado en la instancia |
|---|---|
| Inventario de llaves | Seis registros y dos referencias de edición para las llaves activas. |
| Alias temporal desde HA | La acción devolvió un resultado sin confirmar. Una lectura posterior comprobó que seguía el alias original. |
| Mismo alias desde el editor web oficial | La mutación `xSUpdateKey` devolvió `Unauthorized` con HTTP 200 y sin referencia de seguimiento. El listado oficial confirmó el alias original. |
| App nativa para macOS | La sesión llegó a la pantalla de inicio sin solicitar otro SMS. El menú lateral no respondió al control de la ventana y la escritura nativa quedó sin probar. |
| Logs y opciones | Se revisaron 17 entradas de My Verisure con cero errores de Core y cero pausas de peticiones del proveedor. Gestión desactivada, push habilitado y sondeo de 10 minutos. |

Las pruebas manuales se separaron al menos 30 segundos. No se enviaron
órdenes de alarma. El cambio siguiente de la rama identifica la denegación
de autorización del proveedor sin repetir la mutación ni sondear su estado.

## Sesión de My Verisure para macOS, 2 de diciembre de 2026

La captura de `customers.verisure.es` separó las renovaciones
`xSRefreshLogin` del proceso My Verisure y las llamadas a
`/owa-api/graphql` de `com.apple.WebKit.Networking`. Dos renovaciones
mostraron `OK` y la portada cargó sus consultas de estado y configuración.

Al pulsar el menú desde el control automático, el WebView volvió a cargar
la portada en un intento. En otro, tras reabrir la app, hizo
`GET /owa-static/login` y recibió HTTP 304. Entre la carga de la portada
y esa navegación no se observó una mutación ni un rechazo GraphQL de
sesión. Queda por comparar la misma navegación de forma manual en esa sesión.

La prueba no llegó a guardar un alias desde la app nativa.

### Guardado manual de una llave con verificación SMS

Se observaron dos guardados manuales sobre la misma llave en My Verisure
para macOS. El primero se inició a las 11:22:32 y el segundo a las 11:27:47,
hora de Madrid. Ambos siguieron la misma secuencia en
`customers.verisure.es`.

1. `xSUpdateKey` devolvió el error GraphQL `Unauthorized` dentro de HTTP 200.
2. `xSSendOtp` confirmó el envío del SMS con `res: OK`.
3. Tras la confirmación humana, el mismo `xSUpdateKey` usó las mismas
   variables de negocio y añadió la cabecera de seguridad. Devolvió
   `res: OK` sin referencia de seguimiento.
4. El cliente ejecutó `xSUpdateKeyTrackingStatus` y recibió `OK`.
5. El listado `xSKeys` devolvió el alias solicitado en la misma posición.

Ambos cambios se confirmaron mediante la lectura posterior. El alias de la
última lectura era distinto del alias al inicio de la captura. El análisis
fue de sólo lectura y se omitieron los nombres, identificadores, códigos,
credenciales y valores de cabeceras.

### Verificación local del flujo de HA

Las pruebas con respuestas sintéticas cubren el desafío, el envío a un destino
enmascarado, la confirmación de un solo uso, la caducidad, el cambio de sesión
o de ajustes y la lectura posterior. La respuesta inmediata del proveedor
confirma el cambio solo cuando el inventario devuelve el alias solicitado y
los ajustes preservados. La prueba en la instancia doméstica queda pendiente.
