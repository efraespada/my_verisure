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
