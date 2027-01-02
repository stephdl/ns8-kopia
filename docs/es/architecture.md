# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-kopia por dentro, para desarrolladores. Para el uso diario del módulo, consulte
la [guía del administrador](admin-guide.md).

Esta página da las ideas principales y sus motivos. Los casos especiales se explican en el código,
junto a las líneas que los tratan. Cada sección nombra los archivos que conviene leer.

## Visión general

- Cada equipo ejecuta Kopia y envía sus copias a un único servidor Kopia, en el nodo NS8.
- El servidor las guarda en un único repositorio: un volumen local o un bucket S3.
- El estado del módulo contiene los ajustes, las cuentas de los equipos y los secretos. El módulo los
  escribe en Kopia. Las carpetas que se copian son políticas de Kopia, guardadas en el repositorio.
- Son los equipos los que inician las copias. El módulo no puede iniciar una, solo puede notar que
  falta.
- Dos temporizadores vigilan las copias: una comprobación cada hora, que envía los correos de alerta,
  y una comprobación de integridad cada semana.

## Red

```mermaid
flowchart LR
    subgraph Internet["Equipos, en cualquier lugar"]
        D["Windows, macOS, escritorio Linux<br/>KopiaUI"]
        L["Servidor Linux<br/>comando kopia + temporizador"]
    end
    A[Navegador del administrador]
    subgraph NS8["Nodo NS8"]
        T["Traefik :443"]
        FW["cortafuegos"]
        K["Servidor Kopia<br/>puerto de cliente"]
        V[("repositorio")]
    end
    D & L -- "puerto 51515<br/>certificado fijado" --> FW --> K
    A -- "https://host/<br/>interfaz web de administración" --> T --> K
    K --- V
```

**Los equipos se conectan directamente a Kopia**, en su propio puerto público, 51515 por defecto. No
pasan por Traefik, porque Kopia mantiene una conexión abierta durante toda la copia y Traefik la corta
a los 60 segundos.

**El puerto de cliente usa un certificado del módulo**, autofirmado y válido 10 años. Cada equipo
comprueba su huella SHA256 y nada más. Así, un nombre de host nuevo, una renovación de Let's Encrypt o
el final de los 10 años no detienen las copias.

**Traefik solo sirve la interfaz web de administración**, en el puerto 443. La misma interfaz responde
también en el puerto de cliente, con el mismo inicio de sesión de administrador.

El puerto de cliente debe estar fuera del rango 20000 a 45000. NS8 da los puertos de ese rango a otros
módulos.

## Componentes

```mermaid
flowchart TB
    UI["Interfaz del módulo"] -- acciones --> STATE["Estado del módulo<br/>ajustes, cuentas, secretos"]
    STATE --> APPLY["kopia-apply-config"]
    APPLY -- "cuentas, reglas de acceso, política global" --> K["Servidor Kopia"]
    K --- REPO[("repositorio<br/>volumen o bucket S3")]
    CHECK["kopia-check<br/>cada hora"] --> K
    CHECK -- "correos de alerta" --> SMTP["smarthost del clúster"]
    VERIFY["kopia-verify<br/>cada semana"] --> K
```

### Estado del módulo

| Archivo en `state/` | Contenido |
| --- | --- |
| `secrets/kopia.env` | contraseñas del repositorio, del administrador y de control, claves S3 |
| `secrets/client-hashes.json` | el hash de la contraseña de cada equipo |
| `certs/` | el certificado del módulo y su clave, la autoridad de certificación S3 |
| `clients.json` | los equipos, con el correo de su propietario |
| `alerts.json` | los correos de alerta ya enviados |
| `policies.json` | una copia de las políticas de los equipos y las carpetas, hecha en cada copia de seguridad |

El estado del módulo es la referencia. Kopia guarda sus cuentas en el repositorio, pero en un
repositorio restaurado pueden faltar algunas. `bin/kopia-apply-config` las repone: crea las cuentas que
faltan a partir de su hash, restablece las reglas de acceso y escribe la política global. Se ejecuta
después de `configure-module`, de una actualización y de una restauración. Nunca borra una cuenta, solo
lo hace `remove-client`.

### Repositorio

El primer `configure-module` crea el repositorio, en el volumen `kopia-repository` o en el bucket S3.
Un repositorio existente solo se conecta, nunca se borra.

El propio servidor Kopia hace el mantenimiento, con la identidad fija `server@kopia`. Por eso un nombre
de host nuevo no lo detiene.

Un disco lleno puede dañar un repositorio local. Cuando hay más de 3 GB libres, el volumen recibe un
archivo de 1 GB llamado `RESERVED-SPACE-delete-if-disk-full`. Borrarlo da a Kopia el espacio para
terminar su trabajo.

Consulte `configure-module/40repository`.

### Modo S3

- **Los ajustes nuevos se prueban antes de guardarlos.** `05validate_storage` se conecta al bucket en un
  contenedor temporal. Unas claves erróneas o un bucket equivocado se rechazan, y el servidor en marcha
  mantiene su conexión.
- **Un repositorio nunca se sustituye por uno vacío.** Un bucket vacío solo se acepta en la primera
  configuración.
- **El tipo de almacenamiento queda bloqueado** cuando ya existe un repositorio. Moverlo es un trabajo
  manual, descrito en la [guía del administrador](admin-guide.md#mover-el-repositorio-a-mano).
- **Dos servidores nunca comparten un bucket.** Un clon o una restauración queda detenido hasta que el
  administrador guarda sus ajustes, porque el origen quizá use todavía el bucket.

`state/.s3-connected` marca una instancia conectada a su bucket. Contiene un hash de los ajustes de
conexión, así que un cambio hace que `40repository` se conecte de nuevo. Sin este archivo, una
actualización no arranca la instancia.

### Unidades de systemd

Todas las unidades son unidades de usuario del módulo.

| Unidad | Función |
| --- | --- |
| `kopia.service` | el pod rootless |
| `kopia-server.service` | el servidor Kopia, en ese pod |
| `kopia-check.timer` | comprobación cada hora, consulte [Alertas](#alertas). También se ejecuta sin el servidor, para avisar de que está caído |
| `kopia-verify.timer` | comprobación semanal, consulte [Comprobación de integridad](#comprobación-de-integridad) |
| `kopia-verify-snapshots.service` | comprobación de todas las instantáneas, iniciada después de una restauración |

**Un reinicio corta las copias en curso**, por eso el módulo lo evita. `bin/kopia-restart-server` solo
reinicia el servidor cuando está detenido, o cuando ha cambiado algo que lee al arrancar. Compara un
hash de esos archivos y ajustes con el del último arranque, en `state/.server-config`. Si añade un
archivo que el servidor lee al arrancar, añádalo a ese hash.

**Una actualización nunca arranca una instancia que debe seguir detenida**: una aún sin configurar, un
clon o una restauración que espera al administrador, o un servidor desactivado a mano. Solo
`configure-module` activa `kopia.service`. Consulte `update-module.d/20restart`.

## Equipos

```mermaid
sequenceDiagram
    actor Admin as Administrador
    participant Mod as Módulo
    participant K as Servidor Kopia
    actor User as Usuario del equipo
    Admin->>Mod: añadir un equipo
    Mod->>K: crear la cuenta user@host
    Mod-->>Admin: comando de registro, mostrado una sola vez
    Admin->>User: enviar el comando
    User->>K: ejecutarlo: conectar el equipo
    Note over Admin,User: escritorio: el administrador añade las carpetas<br/>servidor: el script copia el directorio personal
    loop según la planificación
        User->>K: hacer una copia
    end
    Mod->>K: comprobar las copias cada hora
    Mod-->>Admin: correo cuando un equipo tiene retraso
```

### Contraseñas

Cada equipo tiene su propia cuenta `user@host` y su propia contraseña aleatoria. El módulo solo guarda
un hash de ella. La contraseña aparece una sola vez, en el comando de registro.

NS8 guarda la salida de cada tarea en Redis durante unas 8 horas. Para que la contraseña no quede ahí,
la interfaz envía una clave pública con `add-client` y `reset-client-password`, y la acción cifra su
salida para esa clave. Solo la página abierta puede leerla. Sin esa clave, la salida es texto claro. Es
el caso con `api-cli`, o cuando la página no se sirve por HTTPS.

Un restablecimiento da una contraseña nueva a la misma cuenta. El equipo vuelve a encontrar sus copias
anteriores en cuanto ejecuta el comando nuevo.

### Control de acceso

| Un equipo puede | Un equipo no puede |
| --- | --- |
| añadir copias al repositorio | borrar directamente una copia |
| ver y restaurar sus propias copias | ver las copias de otro equipo |
| leer sus propias políticas y la global | cambiar una política o su propia cuenta |

**El administrador elige las carpetas.** En KopiaUI, **New Snapshot** escribe una política, algo que un
equipo no puede hacer. Por eso el administrador crea una política por carpeta, y KopiaUI copia cada
carpeta que tiene una.

**Las copias antiguas caducan igualmente.** Después de cada copia, el equipo pide al servidor que
aplique la retención. Un equipo que deja de hacer copias conserva las últimas.

Estas reglas tienen dos límites:

- Quien tenga el comando de registro puede leer las copias de ese equipo. También puede enviar copias
  falsas con fechas elegidas, que empujan las verdaderas fuera de la retención. La copia de seguridad
  del clúster protege contra esto.
- Las reglas protegen el repositorio, no el equipo. Su usuario puede detener KopiaUI, o dejar fuera
  archivos con un archivo `.kopiaignore`.

Las reglas están en `bin/kopia-apply-config`.

## Alertas

`bin/kopia-check` se ejecuta cada hora. Busca los problemas y envía un correo cuando empieza un problema
y otro cuando termina. La [guía del administrador](admin-guide.md#alertas) enumera todos los correos,
quién los recibe y cuándo.

### Estado de un equipo

Cada carpeta tiene su propio estado. La carpeta activada en peor estado da el estado del equipo.

| Estado | Significado |
| --- | --- |
| `ok` | cada carpeta activada tiene una copia reciente |
| `late` | una carpeta alcanzó el umbral del propietario, 48 horas por defecto |
| `late_admin` | una carpeta alcanzó el umbral de los administradores, 96 horas por defecto |
| `never_seen` | todavía sin copias. El equipo recibe igualmente los correos de retraso, contados desde su creación |
| `disabled` | todas las carpetas están desactivadas. Nunca con retraso |
| `unknown` | Kopia no dio la lista de copias o de políticas |

La antigüedad de una carpeta cuenta desde su última copia, o desde la primera comprobación que la vio
activada si es posterior. Así, una carpeta nueva dispone de todo el plazo antes de tener retraso. Esa
primera fecha es el valor `since` de `alerts.json`.

Una copia fechada más de 1 hora en el futuro no cuenta: el reloj del equipo está mal. La carpeta se
marca como `clock_ahead`.

Los archivos que no se pudieron leer no ponen un equipo en retraso. Se siguen aparte, con sus propios
correos.

Consulte `folder_states()` y `client_reports()` en `kopia_module.py`.

### Pasos de la comprobación

1. Parar si `kopia.service` no está activado: la instancia está detenida a propósito.
2. Esperar unos 2 minutos si el servidor no responde, para que un reinicio normal no envíe ningún correo.
3. Comprobar el servidor y después el disco.
4. Parar si el servidor sigue sin responder. No se sabe nada de los equipos, así que su estado no cambia.
5. Reanudar un mantenimiento que dejó en pausa una copia de seguridad del clúster fallida.
6. Comprobar el bucket S3 y después los equipos.

### Ningún correo perdido, ningún correo repetido

`alerts.json` registra a quién se avisó y de qué. Se le aplican tres reglas:

- **Un correo solo se registra cuando el smarthost lo ha aceptado.** Un correo rechazado se intenta de
  nuevo en la siguiente comprobación.
- **El propietario y los administradores tienen registros separados.** Una dirección de propietario
  errónea nunca retiene el correo a los administradores.
- **Solo `kopia-check` escribe el archivo.** Las acciones lo leen.

El archivo está en un disco que puede llenarse, y es entonces cuando más importa el correo sobre el
disco. Si no se puede escribir, su contenido va a un archivo en memoria, para que el mismo correo no
salga cada hora.

La alerta del disco empieza al 85 % y termina por debajo del 80 %. Ese margen evita un correo cada hora
cuando el disco se queda alrededor de un mismo valor.

Los correos pasan por el smarthost del clúster. No se usan las notificaciones del propio Kopia: fallan
con un smarthost que tiene un certificado autofirmado.

Las reglas están en `kopia_alerts.py`, que no tiene ninguna otra dependencia, y se prueban en
`tests/unit/test_alerts.py`.

## Comprobación de integridad

`bin/kopia-verify` se ejecuta cada domingo a las 03:00. Comprueba que no falta ningún archivo de datos y
después descarga y comprueba una parte de los datos, definida en `verify_percent`. Si no ha terminado,
se detiene justo antes de la ejecución de la semana siguiente y lo registra.

Después de una restauración, se ejecuta una vez con `--snapshots` y lee en su lugar el árbol de cada
instantánea. A una copia que terminó durante la copia de seguridad del clúster le pueden faltar datos en
la copia restaurada, y solo esta comprobación lo detecta.

## Copia de seguridad y restauración

La copia de seguridad del clúster contiene los archivos del estado del módulo y el volumen
`kopia-repository`. La lista está en [state-include.conf](../../imageroot/etc/state-include.conf). El
administrador puede dejar fuera el repositorio. En modo S3 siempre queda fuera, porque está en el bucket.

Antes de la copia de seguridad, `bin/module-dump-state` hace tres cosas:

1. Escribe de nuevo `state-exclude.conf`, para incluir o no el repositorio. NS8 no tiene una opción para
   esto.
2. Guarda las políticas de los equipos y las carpetas en `policies.json`. Están en el repositorio, y sin
   ellas un equipo de escritorio no tiene nada que copiar.
3. Pone en pausa el mantenimiento de Kopia cuando el repositorio está en la copia de seguridad. El
   mantenimiento borra archivos, lo que estropearía la copia. Los equipos pueden seguir con sus copias:
   solo añaden archivos.

Después de la copia de seguridad, `bin/module-cleanup-state` reanuda el mantenimiento. Si la copia de
seguridad falló, `kopia-check` lo reanuda al cabo de 24 horas.

Una restauración recupera el estado y el repositorio, y después `kopia-apply-config` crea de nuevo las
cuentas de los equipos. Si el repositorio no estaba en la copia de seguridad, importa también las
políticas guardadas. Los equipos se reconectan sin ningún cambio.

Una restauración o un clon conserva el puerto de cliente de su origen. Si otra instancia del nodo usa ese
puerto, la nueva queda detenida. En modo S3 siempre queda detenida, como se explica en
[Modo S3](#modo-s3).

## Acciones

Cada acción comprueba su entrada con el `validate-input.json` que tiene al lado, cuando recibe una. Los
ajustes están en
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

| Acción | Finalidad |
| --- | --- |
| **Módulo** | |
| `create-module` | crear las contraseñas y el certificado del módulo |
| `configure-module` | guardar los ajustes, crear o conectar el repositorio, arrancar el servidor |
| `get-configuration` | dar los ajustes, nunca una contraseña |
| `get-health` | dar el estado del servidor, del disco, del bucket S3 y de la última comprobación de integridad |
| `send-test-mail` | enviar un correo de prueba |
| `restore-module`, `clone-module` | arrancar la instancia restaurada o clonada, o dejarla detenida |
| `destroy-module` | cerrar el puerto de cliente en el cortafuegos |
| **Equipos** | |
| `list-clients` | enumerar los equipos con su estado, última copia, tamaño y errores |
| `add-client` | crear un equipo y dar su comando de registro |
| `reset-client-password` | dar una contraseña nueva y un comando de registro nuevo |
| `get-client-enrollment` | dar la URL, la huella y la identidad, sin la contraseña |
| `set-client-owner` | cambiar el correo del propietario |
| `count-snapshots` | contar las instantáneas que quedan con un nombre, antes de usarlo de nuevo |
| `remove-client` | eliminar la cuenta, y sus instantáneas si se pide |
| **Carpetas** | |
| `list-client-folders` | enumerar las carpetas de un equipo con su estado, última copia y errores |
| `add-client-folder` | añadir una carpeta que copiar |
| `disable-client-folder` | detener las copias de una carpeta y conservar sus instantáneas |
| `enable-client-folder` | reanudarlas |
| `set-client-excludes` | definir lo que una carpeta deja fuera de sus copias |
| `remove-client-folder` | eliminar una carpeta y todas sus instantáneas |
