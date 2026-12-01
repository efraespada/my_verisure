# Implantación de gestión en Home Assistant

La revisión del 1 de diciembre contrastó el [cliente oficial español 3.9.0](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
con los SDDs y la [matriz de pantallas nativas](2026-11-24-configuration-screen-audit.md).
La aplicación macOS mostraba la ruta de estado del sistema. La conexión de la
sesión observada estaba cifrada. La evidencia de contratos procede de los
módulos públicos y de respuestas sintéticas. El primer despliegue y sus lecturas reales constan en el
[informe de Home Assistant](../validation/2026-12-01-installation-management-ha.md).

| Capacidad | Contrato del cliente oficial | Implementación en la rama |
|---|---|---|
| Inventario físico | Lista detallada por instalación | Fichas por servicio, tipo e ID interno. Identificador HA opaco y estable. Las entidades existentes conservan sus dispositivos. |
| Alias y modos de sensor | `xSUpdateDevice`, `xSGetDeviceProgram`, `xSUpdateDeviceProgram` y seguimientos con referencia | Alias y programa por dispositivo activo en FAST/FSW. Los dos parciales se pueden gestionar por separado. [Ficha y modos](https://customers.verisure.es/3.9.0/static/js/8906.0742652a.chunk.js) |
| Timbre | `xSUpdateChime`, `xSUpdateChimeStatus` | Activar/desactivar la configuración del contacto ShockSensor en FAST/FSW. [Timbre](https://customers.verisure.es/3.9.0/static/js/9852.041345d3.chunk.js) |
| Tiempos | `xSGetPanelConfig`, `xSUpdatePanelConfig`, `xSGetAlarmPartitions` | Lectura y edición legacy y por particiones según servicio. La edición por particiones se incorporó después de la prueba real. [Tiempos](https://customers.verisure.es/3.9.0/static/js/1140.8509fe48.chunk.js) |
| Wi-Fi | `xSGetWifiConnectionFast` y `xSGetConnectionConfig`, setters FAST/CU | Lectura del SSID. Edición WPA2 en un formulario privado. FAST espera el resultado de cada fase, y ambos modelos verifican el SSID tras el cambio. [Wi-Fi](https://customers.verisure.es/3.9.0/static/js/6712.14eb0673.chunk.js) |
| Confort | `xSComfort` y `xSComfortConfig` | Lecturas presentes de sensores y previsión exterior bajo demanda. La rama posterior permite consultar y editar umbrales. [Confort](https://customers.verisure.es/3.9.0/static/js/1636.07d57b53.chunk.js) |
| Mantenimiento y pilas | `xSListAppointment`, `xSGetMaintenanceHistory`, `xSDiyList`, `xSDiyGetBatteriesTracking` | Citas, historial, tareas guiadas y datos básicos de entrega para casos con envío. [Historial](https://customers.verisure.es/3.9.0/static/js/4442.0558b6e8.chunk.js) |
| Rutinas | `xSScheduler`, `xSProtectMe`, `xSDoorlockScheduler`, `xSSmartRoutines`, `xSNotifyScheduler` | Lectura por fuente explícita y edición de la preferencia global de avisos de rutinas legacy. [Rutinas](https://customers.verisure.es/3.9.0/static/js/1243.845e08be.chunk.js) · [Avisos](https://customers.verisure.es/3.9.0/static/js/3315.bcff70c2.chunk.js) |
| Llaves | `xSKeys`, `xSUpdateKey`, `xSKeyupdStatus` | Inventario privado y edición del alias en FAST/FSW, con confirmación y relectura de los campos preservados. [Llaves y mandos](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js) |
| Usuarios | `xSUsers` | Lectura privada de rol, acceso y permisos por modo en los paneles que usan la lista completa. [Lista de usuarios](https://customers.verisure.es/3.9.0/static/js/1921.dc56c213.chunk.js) |
| Avisos Conéctame | `xSProtectMe`, `xSUpdateProtectMe` | Cambio de nombre conservando condición y programación en FAST/FSW. [Cliente oficial](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) |
| Historial de entrega de pilas | `xSDiyGetBatteriesTrackingDetails` | Etapas e incidencias de un caso actual identificado en `xSDiyList`. [Cliente oficial](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) |

Home Assistant reutiliza su registro de dispositivos, sus selectores de acciones
y su flujo de reconfiguración. El core modela selección, capacidad y confirmación
sin importar HA. Las peticiones comparten la admisión del proveedor. Dentro de
una operación se dejan cinco segundos entre consultas y se permiten hasta doce
sondeos, con un plazo de 65 segundos. La sesión debe seguir siendo la misma
durante la operación. Una respuesta ambigua termina la operación sin replay.

Las pruebas específicas cubren las confirmaciones, el aislamiento de entradas,
la selección de dispositivos, las variantes de panel y el descarte de secretos.
La suite completa usa Home Assistant Core 2026.11.2.

Quedan por verificar en un panel compatible los tiempos por partición y los
umbrales de Confort, las escrituras de citas y alias de llaves, la preferencia de
avisos, la consulta de entrega de pilas, el cambio de nombre de Conéctame y la
lectura de permisos en un panel particionado. El procedimiento físico asistido,
el cambio de horarios de programas y los cambios de acceso de llaves siguen en
diseño. Los permisos, efectos y estados finales se verifican con el modelo y
servicio correspondientes.
