# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-kopia por dentro. Para el uso diario del módulo, consulte la
[guía del administrador](admin-guide.md).

## Red

```mermaid
flowchart LR
    subgraph Internet["Machines, anywhere"]
        W[Windows<br/>KopiaUI]
        L[Linux<br/>kopia CLI + timer]
        M[macOS<br/>KopiaUI]
    end
    A[Admin browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443<br/>Let's Encrypt"]
        FW["firewall<br/>service kopiaN"]
        subgraph Pod["rootless pod of kopiaN"]
            K["kopia server start<br/>0.0.0.0:CLIENT_PORT<br/>module certificate"]
        end
        V[("volume<br/>kopia-repository")]
    end
    W & L & M -- "HTTPS gRPC :51515<br/>pinned SHA256 fingerprint" --> FW --> K
    A -- "https://host/<br/>admin web UI" --> T -- "https://127.0.0.1:CLIENT_PORT<br/>skip_cert_verify" --> K
    K --- V
```

Los equipos se conectan directamente a Kopia por su propio puerto público, 51515 de forma
predeterminada. Nunca pasan por Traefik: su tiempo de espera de lectura de 60 segundos corta
cualquier copia de más de un minuto, porque Kopia mantiene un único flujo gRPC durante toda la
copia.

En ese puerto Kopia sirve TLS con un certificado del módulo, autofirmado y válido 10 años. Los
equipos fijan su huella SHA256 e ignoran sus fechas, así que su caducidad no detiene las copias,
y un cambio de nombre de host o una renovación de Let's Encrypt nunca las rompen. Traefik sirve
solo la interfaz web de administración en el 443, con Let's Encrypt si lo pide. La misma interfaz
web responde también en el puerto de cliente, tras el mismo inicio de sesión de administrador.

Los clientes solo abren conexiones salientes. En el lado de NS8, el módulo abre el puerto de
cliente en el cortafuegos. El puerto debe estar fuera del rango del asignador de puertos de NS8
(20000 a 45000), para que el asignador nunca lo entregue a otro módulo.

## Componentes

```mermaid
flowchart TB
    UI["Module UI<br/>Status, Machines, Settings,<br/>Policies, Alerts"] -- actions --> ACT
    subgraph State["module state (backed up)"]
        S1["secrets/kopia.env<br/>repository, admin, control passwords,<br/>S3 keys"]
        S2["secrets/client-hashes.json<br/>scrypt hash per machine"]
        S3["certs/client.pem<br/>client-key.pem, s3-ca.pem"]
        S4["clients.json<br/>machine list, owner email"]
        S5["alerts.json<br/>mails already sent"]
        S6["policies.json<br/>machine and folder policies,<br/>copied at each backup"]
    end
    ACT["actions<br/>configure-module, add-client,<br/>reset-client-password, ..."] --> State
    ACT --> APPLY["bin/kopia-apply-config"]
    APPLY -- "users, ACLs, global policy" --> K[Kopia server]
    T1["kopia-check.timer<br/>hourly"] --> CHECK["bin/kopia-check"]
    CHECK -- "snapshot list --all" --> K
    CHECK -- "stale backup mails" --> SMTP["cluster smarthost"]
    T2["kopia-verify.timer<br/>Sunday 03:00"] --> VERIFY["bin/kopia-verify<br/>content verify,<br/>share set in Policies"]
    VERIFY --> K
    K --- REPO[("kopia-repository<br/>in the module backup")]
```

El estado del módulo es la fuente de verdad. Kopia guarda sus usuarios en el repositorio, pero al
repositorio le pueden faltar algunos: una cuenta creada mientras la copia de seguridad copiaba
el repositorio,
o una copia tomada antes de que el repositorio formara parte de ella. Por eso
`kopia-apply-config` empuja el estado hacia Kopia: crea las cuentas que faltan con su hash
guardado, restablece las ACL si se han desviado y define la política global. Nunca borra una
cuenta. Solo `remove-client` lo hace. Se ejecuta después de `configure-module`, `update-module` y
una restauración.

El repositorio es un repositorio Kopia en sistema de archivos en el volumen `kopia-repository`, o
un repositorio S3 cuando `REPOSITORY_BACKEND=s3`. Se crea en el primer `configure-module`, con la
contraseña generada por `create-module`. El servidor ejecuta él mismo el mantenimiento, con la
identidad fija `server@kopia` definida cuando se crea el repositorio, así que un cambio de host
no lo detiene.

Cuando hay más de 3 GB libres en el momento de la creación, el volumen recibe un archivo de 1 GB,
`RESERVED-SPACE-delete-if-disk-full`. Borrarlo da a Kopia margen para terminar su trabajo cuando
el disco está lleno. Un disco lleno puede dañar un repositorio en sistema de archivos.

### Modo S3

`05validate_storage` prueba primero los nuevos ajustes S3 en un contenedor desechable, con un
archivo de configuración temporal, antes de que `10save` guarde nada. Las claves erróneas, un
bucket erróneo o un certificado incorrecto se rechazan ahí y el servidor en marcha conserva su
conexión. Un sitio sin repositorio solo se acepta para el primero: una vez que existe un
repositorio, un bucket o prefijo nuevo ya debe contenerlo. Después `40repository` se conecta con
`kopia repository connect s3`, y crea el repositorio solo en la primera configuración, cuando
Kopia responde que el sitio no contiene ninguno. Las claves S3 están en `secrets/kopia.env` como
`AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY`, que Kopia lee, y una autoridad de certificación
en `certs/s3-ca.pem`. `kopia repository connect` copia todo eso en `repository.config`, en el
volumen `kopia-config`. Ese volumen no se incluye en la copia de seguridad, así que una
restauración vuelve a conectar a partir del estado.

`state/.s3-connected` contiene un hash de las opciones, las claves y la autoridad usadas en la
última conexión. Cuando deja de coincidir, `40repository` detiene el servidor y vuelve a
conectar. Si eso falla, arranca el servidor con la conexión anterior. El tamaño de la caché se
guarda con `kopia cache set`, y `kopia-restart-server` reinicia el servidor cuando ha cambiado
`CACHE_SIZE_GB`.

`05validate_storage` rechaza un cambio de `REPOSITORY_BACKEND` una vez que existe un
repositorio, salvo que el servidor en marcha ya use el backend solicitado. Así termina el
traslado manual de la guía del administrador. Existe un repositorio cuando el volumen local
contiene `data/kopia.repository.f`, cuando está `state/.s3-connected`, o cuando `restore-module`
o `clone-module` escribieron `state/.restored`. El clon de una instancia S3 elimina el
`.s3-connected` copiado, y `update-module` deja detenida una instancia S3 sin ese archivo, así
que nunca arranca sobre el bucket de su origen antes de que el administrador guarde sus ajustes.

### Unidades de systemd

Todas las unidades son unidades de usuario del módulo.

| Unidad | Función |
| --- | --- |
| `kopia.service` | el pod rootless |
| `kopia-server.service` | el contenedor de `kopia server start` |
| `kopia-check.timer` | cada hora, ejecuta `bin/kopia-check`: comprobación del servidor, comprobación del disco, estados de las carpetas, correos de retraso y de error, reanudación del mantenimiento, comprobación del bucket S3. Arranca sin el servidor |
| `kopia-verify.timer` | domingo a las 03:00, ejecuta `bin/kopia-verify`: comprobación de integridad semanal |
| `kopia-verify-snapshots.service` | se inicia después de una restauración, ejecuta `bin/kopia-verify --snapshots` |

`configure-module` y `update-module` llaman a `bin/kopia-restart-server`, ya que un reinicio corta
las copias en curso. Reinicia el servidor cuando `kopia-server.service` no está activo, o cuando
ha cambiado la huella de `state/.server-config`. La huella es un SHA256 de `TRAEFIK_HOST`,
`CLIENT_PORT`, `KOPIA_IMAGE` y `CACHE_SIZE_GB`, de `secrets/kopia.env` y `certs/client.pem`, y de
`systemctl --user cat kopia.service kopia-server.service`, drop-ins incluidos. Las líneas en
blanco y las líneas de comentario de las unidades se descartan, así que solo cuenta un cambio de
directiva. Un archivo que el servidor lea al arrancar debe añadirse a la huella. Primero ejecuta
`systemctl --user daemon-reload`, para que systemd reinicie con los archivos de unidad cuyo hash
ha calculado, incluso después de una edición a mano. Si la recarga o una lectura fallan, el
script lo registra y sale con 1: no reinicia nada y conserva la huella antigua, así que la
siguiente ejecución lo intenta de nuevo. Escribe la nueva huella solo después de un reinicio
correcto. Reinicia `kopia.service` y después arranca `kopia-server.service`: una sola petición
para ambas unidades mata el pod mientras arranca. La versión 1.5.3 no incluía ninguna unidad en
el hash, así que la primera actualización desde ella reinicia el servidor una vez.

`update-module.d/20restart` no hace nada cuando `kopia.service` no está habilitado. Solo
`configure-module` lo habilita, después de guardar el host. Así, una actualización deja detenida
una instancia nunca configurada, un clon o una restauración en espera y un servidor desactivado
a mano. También deja detenida una instancia S3 sin `.s3-connected`. En caso contrario habilita
los temporizadores, llama a `kopia-restart-server` y ejecuta `kopia-apply-config`.

## Equipos

```mermaid
sequenceDiagram
    actor Admin
    participant UI as Module UI
    participant Mod as Module
    participant K as Kopia server
    actor User as Machine user
    Admin->>UI: Add a machine (user, host, owner email)
    UI->>Mod: add-client
    Mod->>K: server user add user@host (password hash)
    Mod-->>UI: enrollment commands with the password
    Note over UI: shown once, copy it now
    Admin->>User: give the script
    User->>K: repository connect server<br/>--server-cert-fingerprint, --override-username/hostname
    Note over User: password goes to the OS keyring
    Note over User: desktop: the admin adds folders as policies<br/>server: the script backs up the home
    loop every N hours (KopiaUI or systemd timer)
        User->>K: snapshot create
    end
    Mod->>K: hourly snapshot list --all
    Mod-->>Admin: mail when a machine is late
```

Cada equipo tiene su propia cuenta `user@host` y su propia contraseña aleatoria. El módulo guarda
solo el hash scrypt de esa contraseña. La contraseña aparece una sola vez, dentro del script de
registro devuelto cuando se añade el equipo o se restablece su contraseña.

El núcleo conserva la salida de las tareas en Redis unas 8 horas. La interfaz envía la clave
pública de un par de claves RSA que solo existe en la página, en el campo `public_key` de
`add-client` y `reset-client-password`. La acción cifra su salida para esa clave, así que en Redis
solo llega texto cifrado y la contraseña no se puede leer desde ahí. Si se llaman desde `api-cli`
sin `public_key`, las dos acciones devuelven texto sin cifrar. La interfaz hace lo mismo cuando
el navegador no tiene WebCrypto, lo que solo ocurre cuando la página no se sirve por HTTPS.

Un restablecimiento da a la misma identidad una contraseña nueva. El equipo encuentra sus
instantáneas antiguas después de ejecutar el script nuevo. Hasta entonces, la contraseña antigua
de su almacén de claves deja de funcionar.

### Control de acceso

ACL predeterminadas: un equipo ve y crea solo sus propias instantáneas, y no puede borrar
ninguna. Lee sus políticas, la política del host y la política global. Puede añadir contenido al
repositorio, lo que toda copia necesita. No puede cambiar ninguna política ni su propia cuenta.

Por eso un equipo de escritorio no puede elegir sus propias carpetas. En KopiaUI,
**New Snapshot** (nueva instantánea) escribe una política, y el equipo solo lee sus políticas. En
su lugar, el administrador crea una política para cada carpeta, y KopiaUI toma instantáneas de
todas las carpetas que tienen una.

Las instantáneas antiguas siguen caducando: después de cada instantánea el equipo pide al
servidor que aplique la retención de la política, y el servidor las borra. Un equipo que deja de
hacer copias conserva sus últimas instantáneas.

Cualquiera que tenga el script puede leer y restaurar las copias de ese equipo, desde cualquier
sitio, pero no borrarlas directamente. No es una protección completa: un equipo fija la hora de
sus propias instantáneas, así que un script robado puede crear instantáneas falsas que expulsen
las reales de la retención. La copia del clúster, con su propia retención, es la alternativa.

Las ACL protegen las políticas en el repositorio, no el propio equipo. Su usuario puede seguir
dejando fuera cualquier carpeta con un archivo `.kopiaignore`, que nunca pasa por el servidor.
Ese mismo usuario también puede detener KopiaUI o desconectarse del repositorio. El módulo no
puede obligar a un equipo a hacer copias. Solo puede detectarlo.

## Alertas

`kopia-check` se ejecuta cada hora y calcula el estado de cada carpeta de cada equipo con
`folder_states()` en `kopia_module.py`. Una carpeta es cualquier ruta con una política o una
instantánea, incluidas las instantáneas incompletas. Las rutas se comparan de forma exacta, como
en Kopia: `C:\Users\X` y `c:\users\x` son dos carpetas. Una carpeta cuya propia política tiene una
programación manual está desactivada y nunca tiene retraso. Una programación manual sobre todo el
equipo no cuenta.

La antigüedad de una carpeta activada es el momento actual menos la más tardía de dos fechas: su
instantánea utilizable más reciente y `since`, el momento en que `kopia-check` vio por primera
vez la carpeta activada. Una instantánea utilizable está completa y termina como máximo 1 hora en
el futuro. Una posterior se debe a un reloj erróneo en el equipo: no cuenta para la antigüedad,
el tamaño ni los errores, y la carpeta recibe `clock_ahead` mientras exista esa instantánea. La
peor carpeta activada determina el estado del equipo. Un equipo sin ninguna instantánea
utilizable está en `never_seen` y cuenta desde el día en que se creó su cuenta, así que un equipo
de escritorio que se quede sin carpetas también recibe los correos de retraso. Un equipo con
todas las carpetas desactivadas no tiene retraso nunca y tiene el estado `disabled`.

`since` está en `alerts.json`, bajo `folders`, y `kopia-check` es el único que lo escribe. Las
acciones lo leen con los mismos valores predeterminados, así que una carpeta que `kopia-check`
aún no ha visto cuenta desde ahora en todas partes. Una carpeta desactivada pierde su `since`: al
reactivarla, obtiene un plazo completo. `kopia-check` no puede ver una carpeta desactivada y
reactivada, o quitada y añadida de nuevo, entre dos ejecuciones. El `since` antiguo permanece
entonces, y la carpeta puede tener retraso de inmediato.

Cada equipo tiene dos registros bajo `machines`, `owner` y `admin`. Cada uno tiene `at`, el
momento del último correo de retraso a ese rol, y `folders`, las carpetas de las que se informó a
ese rol. Una carpeta sale de la lista en cuanto deja de tener retraso para ese rol, sin correo.
Un rol recibe un correo de retraso cuando una de sus carpetas con retraso no está en su lista: de
inmediato si no hay registro, y si no, no antes de 24 horas después de `at`. Un `at` en el futuro
no se considera fiable y no retiene el correo. El correo nombra todas las carpetas con retraso
para ese rol, primero las nuevas, y todas pasan a estar informadas. No da ninguna antigüedad: la
lista muestra la última copia de cada carpeta. Un rol informado sobre el equipo completo, la ruta
vacía, cuenta como informado sobre todas las carpetas que sigan con retraso en la ejecución en
que aparece la primera copia. Esas carpetas sustituyen a la ruta vacía, sin correo. Un equipo que
pasa del nivel de administradores al nivel de propietario no recibe ningún correo. Si una carpeta
vuelve a superar más tarde el nivel de administradores, estos reciben un correo nuevo. El correo
de vuelta a la normalidad sale cuando no hay ninguna carpeta con retraso para el propietario, a
cada rol que tenga un registro, y lo elimina.

Un registro solo existe cuando ese rol recibió su correo de retraso, así que un propietario
rechazado nunca retiene a los administradores. Las reglas están en `kopia_alerts.py`, que no
importa código de agente, de SMTP ni de Kopia. `kopia-check` guarda el archivo después de cada
correo que sale. Si muere entre el smarthost y ese guardado, el último correo sale de nuevo en la
siguiente ejecución. Un rol sin ninguna dirección no tiene registro: recibe su correo cuando se
define una dirección. Un propietario que además es administrador recibe solo el correo de vuelta
de los administradores, y este borra ambos registros. Un correo a los administradores cuenta como
entregado cuando uno de ellos lo ha aceptado. `send_mail()` registra las direcciones rechazadas.

`alerts.json` está de forma predeterminada en el mismo disco que el volumen `kopia-repository`,
así que ese disco puede estar lleno. Un guardado nunca detiene la ejecución. Cuando no se puede
escribir `alerts.json`, `State` registra un aviso, elimina el `alerts.json.tmp` parcial y escribe
el mismo contenido en `kopia-alerts.json`, en el directorio de ejecución del usuario de la
instancia: `XDG_RUNTIME_DIR`, o `/run/user/<uid>`. Ese directorio está en memoria, así que el
correo de disco lleno no se envía de nuevo cada hora. `State.load()` prefiere ese archivo, que
solo existe mientras es más reciente, y lo ignora cuando está dañado. Las acciones lo leen del
mismo modo y no escriben nada. El primer guardado que funciona en `alerts.json` lo elimina. Un
reinicio del sistema lo pierde: vuelve el estado de `alerts.json`, y un correo puede enviarse de
nuevo. Cuando no se puede escribir ninguno de los dos archivos, la ejecución continúa y lo
registra, y los correos de esa ejecución pueden repetirse en la siguiente.

Un archivo sin una clave `folders` de primer nivel procede de una versión anterior. En esa
primera ejecución, antes de cualquier correo, cada `since` es la última instantánea utilizable de
la carpeta. Una carpeta sin ninguna cuenta desde ahora, excepto en un equipo que tenga un
registro. Ahí cuenta desde la instantánea utilizable más reciente del equipo, incluidas las
carpetas desactivadas, o desde la fecha de creación si no hay ninguna: la fecha desde la que
contaba la versión antigua. Las acciones leen el archivo con la misma regla. Cada registro
existente recibe las carpetas que ahora tienen retraso para su rol, y conserva su `at`. Un equipo
ya avisado no recibe ningún correo nuevo. Un equipo que se mostraba erróneamente al día recibe
sus correos de retraso. Los valores antiguos se convierten al leerlos: `"ok"` no da ningún
registro, `"owner"` el registro del propietario, `"admin"` ambos, con `at` fijado en el momento
de la conversión. Cuando `policy list` falla, no se evalúa nada, no sale ningún correo, `since` y
los registros quedan como están, y la siguiente ejecución sigue siendo la primera. Una versión
anterior del módulo no puede leer el formato nuevo.

Los errores de lectura se siguen aparte, bajo `errors` en `alerts.json`. Un equipo está en
errores cuando la instantánea utilizable más reciente de una de sus carpetas activadas tiene un
`stats.errorCount` distinto de cero. Kopia guarda la ruta y el motivo de cada error en
`rootEntry.summ.errors` del manifiesto, así que `snapshot list` lo da todo sin abrir la
instantánea. Esa lista contiene también los errores que una política ignora, sin nada que permita
distinguirlos, así que el recuento procede solo de `stats.errorCount`. El propietario y los
administradores reciben un correo cuando el equipo entra en errores y otro cuando vuelve a estar
limpio.

`kopia-check` se ejecuta en este orden:

1. Si `kopia.service` no está habilitado, se detiene ahí y no escribe nada. Esto cubre una
   instancia nunca configurada, un clon en espera y una restauración en espera. La prueba se hace
   antes de cualquier prueba de puerto: en un clon en espera el puerto responde 401, pero quien
   responde es la instancia de origen. Un aviso pide guardar los ajustes cuando
   `kopia-server.service` está en
   ejecución de todos modos. `update-module.d/20restart` se detiene en la misma prueba, así que
   una actualización del módulo no arranca ninguna instancia de ese tipo.
2. Si la raíz del servidor no responde 401, espera con `wait_server()`: 60 intentos separados
   2 segundos, unos 2 minutos cuando el puerto rechaza, más cuando la conexión se queda colgada.
   Un reinicio normal cabe en ese tiempo.
3. Lee `alerts.json` y los ajustes, después de la espera.
4. Envía el correo de servidor caído o recuperado.
5. Comprueba el disco, con el servidor operativo o caído.
6. Con el servidor caído se detiene ahí, con salida 0, y no guarda nada salvo `server_up` y
   `disk_full`. No se convierte un archivo antiguo ni se crea ninguna clave `folders`, así que la
   siguiente ejecución con el servidor sigue siendo la primera. La pausa de mantenimiento
   caducada también espera al servidor.
7. Con el servidor operativo: reanudación del mantenimiento, comprobación del bucket S3, equipos
   y después un guardado completo.

`kopia-check.service` tiene `After=kopia-server.service` y ningún `Requisite=`, así que se
ejecuta sin el servidor. Las dos unidades de verificación conservan `Requisite=`: necesitan el
servidor, y un comando fallido ahí enviaría un falso "verification failed".

`server_up` y `storage_reachable` siguen una misma regla, `admin_mail_due()` en
`kopia_alerts.py`. `false` significa que se informó a los administradores. Una clave ausente es
`true`. Sin destinatarios administradores la clave vuelve a `true`, "no informados", y no sale
ningún correo, de modo que el correo sale cuando se define un administrador. En otro caso, sale
un correo cuando el estado difiere del guardado, y el estado nuevo se guarda solo cuando se ha
aceptado un correo. Un correo rechazado se vuelve a intentar en la siguiente ejecución. Un correo
de recuperación nunca espera a los administradores: no se informó a nadie del problema. Un
`storage_reachable: false` escrito por una versión anterior, que lo guardaba con o sin correo,
cuenta como informado cuando hay administradores definidos.

`disk_full` sigue la misma regla, con `false` como valor normal. El disco es el volumen
`kopia-repository`, o `kopia-cache` en modo S3, leído con `podman volume inspect` y `statvfs`,
así que no hace falta ningún contenedor. Un volumen enlazado se lee en su dispositivo. Ambos
umbrales comparan `percent` de `disk_usage()`, redondeado a un decimal como lo muestra la página
Estado. El disco está lleno a partir del 85 %, es normal por debajo del 80 % y entre ambos
conserva el valor guardado: `disk_full()` en `kopia_alerts.py`. Una clave ausente es `false`, y
un disco normal no la añade. Cuando no se puede leer el volumen, o su total es 0,
`disk_usage()` devuelve `None`: no hay correo, y la clave queda como está, incluso sin
administradores. No sale ningún recordatorio mientras el disco siga lleno: la comprobación
registra un error en cada ejecución. El umbral procede de `km.DISK_WARNING_PERCENT`, que
`get-health` también da a la página Estado.

En modo S3 la comprobación lee además un blob pequeño del bucket a través del servidor. Cuando
esa lectura falla, vuelve a pedir el estado al servidor: si el servidor se ha detenido entretanto,
el estado del bucket queda como está y no sale ningún correo.

Los correos pasan por el smarthost del clúster, desde `noreply@<host>` salvo que se defina un
remitente. No se usan los perfiles de notificación nativos de Kopia: verifican el certificado del
servidor SMTP y fallan contra un smarthost con un certificado autofirmado.

## Comprobación de integridad

`kopia-verify` se ejecuta los domingos a las 03:00. Siempre comprueba el índice y que existan
todos los packs, y después descarga y comprueba la parte de los datos definida en
`verify_percent`. Se detiene tras 6 días y 23 horas, justo antes de la siguiente ejecución
semanal, y registra la ejecución como no terminada.

Con `--snapshots` recorre en su lugar todos los árboles de instantáneas
(`kopia snapshot verify`). Esto se ejecuta una vez después de una restauración: a una instantánea
que terminó mientras la copia de seguridad copiaba el repositorio le pueden faltar datos en la copia
restaurada, y solo un recorrido de las instantáneas lo encuentra.

## Copia de seguridad y restauración

La copia del módulo contiene `state/secrets`, `state/certs`, `state/clients.json`,
`state/alerts.json`, `state/policies.json` y el volumen `kopia-repository`
([state-include.conf](../../imageroot/etc/state-include.conf)). Deja fuera el archivo de espacio
reservado y los blobs `*.tmp.*` que Kopia aún está escribiendo
([state-exclude.conf](../../imageroot/etc/state-exclude.conf)).

El núcleo no ofrece ninguna opción para dejar fuera un volumen en el momento de la ejecución,
pero llama a `module-dump-state` antes de leer `state-exclude.conf`. Por eso `module-dump-state`
reescribe ese archivo en el directorio de instalación en cada copia: con
`BACKUP_REPOSITORY=False` añade `volumes/kopia-repository/data`, y si no, quita esa línea.
`update-module` recupera el archivo distribuido, y la siguiente copia lo vuelve a escribir.
`transfer-state` usa sus propias reglas de rsync, así que la clonación y el traslado siempre
copian el volumen.

`module-dump-state` guarda además todas las políticas salvo la global en `state/policies.json`,
con `kopia policy export`. Las políticas de carpeta están en el repositorio, y sin ellas un
equipo de escritorio no tiene nada que copiar.

El mantenimiento de Kopia reescribe índices y borra packs, lo que rompería restic mientras lee
el volumen. Así que cuando el volumen está en la copia, `module-dump-state` pone en pausa el
mantenimiento y `module-cleanup-state` lo reanuda después. Si la copia falla antes de la
limpieza, `kopia-check` reanuda una pausa de más de 24 horas. Los equipos siguen haciendo copias
durante la copia del clúster: los packs de Kopia no cambian una vez escritos.

En modo S3 `module-dump-state` siempre deja fuera el volumen y nunca pone en pausa el
mantenimiento: el repositorio está en el bucket y restic no lo lee.

`restore-module` restaura el estado y el volumen, y después `kopia-apply-config` vuelve a crear
las cuentas de equipo a partir de sus hashes e importa las políticas guardadas que le falten al
repositorio: todas ellas después de una copia sin el repositorio. Después,
`kopia-verify-snapshots.service` comprueba todas las instantáneas. El puerto de cliente se
conserva: cuando lo ocupa otra instancia del nodo, la instancia restaurada queda detenida.
`clone-module` sigue la misma regla. En modo S3 ambas quedan detenidas en cualquier nodo, ya que
el origen puede seguir escribiendo en el mismo bucket.

## Acciones

| Acción | Finalidad |
| --- | --- |
| `create-module` | generar las contraseñas del repositorio y de control y el certificado del módulo |
| `configure-module` | ajustes, después creación del repositorio y `kopia-apply-config` |
| `get-configuration` | ajustes, nunca una contraseña |
| `add-client` | crear `user@host`, devolver los scripts con la contraseña |
| `reset-client-password` | contraseña nueva, devolver los scripts nuevos |
| `get-client-enrollment` | URL, huella e identidad, sin la contraseña |
| `list-clients` | equipos con la última copia, `folder_count`, `total_size` de la última instantánea utilizable de cada carpeta activada, `error_count` y el estado de la peor carpeta activada: `ok`, `late`, `late_admin`, `never_seen` sin ninguna instantánea utilizable, o `unknown` cuando falla `snapshot list` o `policy list`. Un equipo con al menos una carpeta, todas desactivadas, está en `disabled`, con o sin copia |
| `list-client-folders` | carpetas de un equipo, con `state` (`ok`, `late`, `late_admin` o `disabled`), `clock_ahead`, y la fecha, el tamaño y los errores de lectura de su última instantánea utilizable (1000 enumerados como máximo, incluidos los errores que una política ignora). Lee `alerts.json` y nunca lo escribe |
| `remove-client` | eliminar la cuenta, y sus instantáneas con `delete_snapshots` |
| `count-snapshots` | contar las instantáneas que quedan de un `user@host`, antes de volver a añadirlo |
| `get-health` | servidor, uso del disco (el disco de la caché en modo S3) con el umbral de alerta `warning_percent`, o `null` cuando no se puede leer, última comprobación de integridad, y el bucket S3 con si responde |
| `send-test-mail` | enviar un correo de prueba a `recipient` a través del smarthost |
| `restore-module` | restaurar el estado, volver a crear las cuentas, comprobar las instantáneas. En modo S3 espera detenida hasta que se guarde |
| `clone-module` | arrancar una instancia clonada salvo que su puerto esté ocupado. En modo S3 siempre espera detenida hasta que se guarde |
| `destroy-module` | cerrar el puerto de cliente en el cortafuegos |

Cada acción valida su entrada con un `validate-input.json` situado junto a ella. Todos los campos
de configuración están en
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).
