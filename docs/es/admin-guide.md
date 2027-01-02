# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo y registra los equipos. La
persona que usa un equipo tiene su propia [guía del usuario](user-guide.md). El funcionamiento
interno del módulo se describe en [arquitectura](architecture.md).

Los ejemplos usan la instancia `kopia1`.

## Instalación

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `kopia1`.

Una instancia sirve a una sola empresa: las ACL mantienen separados los equipos dentro de un
mismo repositorio. Ejecute varias instancias en un nodo solo para alojar a varios clientes, cada
uno con su propio repositorio, contraseña, disco y puerto.

## Páginas del módulo

**Estado** muestra los servicios, el disco del repositorio con una barra de uso, la última
comprobación de integridad y los estados de los equipos. Haga clic en el número de un estado
para abrir los equipos que están en él. Aparece un aviso cuando el disco está lleno al 85 %, y
cuando la última comprobación de integridad falló o no terminó. Los avisos del disco y de la
comprobación sin terminar enlazan con la página Políticas. Al 85 % los destinatarios
administradores también reciben un correo (consulte [Alertas](#alertas)).

**Equipos** enumera los equipos con su última copia y su estado. Busque por nombre o
propietario, y filtre por estado. Desde ahí añade un equipo, restablece su contraseña, consulta
sus datos de conexión o lo quita. **Editar propietario** en el menú de la página del equipo
cambia la dirección de correo que recibe el primer mensaje cuando deja de hacer copias. Haga
clic en un equipo para abrir su página, donde elige sus carpetas y lo que cada una deja fuera.

**Ajustes** contiene el host, Let's Encrypt para la interfaz web de administración, el puerto de
cliente, la contraseña de administración y si la copia del clúster incluye el repositorio.

**Políticas** contiene la política global de todos los equipos (programación, retención,
compresión, exclusiones) y la parte de los datos que lee la comprobación de integridad semanal.
Cada campo de retención muestra cuánto tiempo atrás llega, y un resumen da la antigüedad de la
instantánea más antigua conservada. Estos periodos suponen una instantánea en cada intervalo.

**Alertas** contiene los plazos del propietario y de los administradores, los destinatarios, el
remitente y el idioma. Aparece un aviso cuando no hay ningún destinatario administrador. El
correo de prueba está en su propio recuadro, bajo el formulario, y usa el remitente y el idioma
guardados: guarde los cambios antes de enviarlo.

Antes de definir el host, Políticas y Alertas solo muestran un enlace a Ajustes.

Cada página guarda solo sus propios campos. Guardar o actualizar el módulo reinicia el servidor
solo cuando ha cambiado el host, el puerto, la imagen, el tamaño de la caché, una contraseña, el
certificado o una unidad de systemd del servidor, ya que un reinicio corta las copias en curso.
Una actualización también arranca un servidor detenido. La primera actualización desde la versión
1.5.3 o anterior lo reinicia una vez. Para mantener un servidor detenido, consulte
[Detener un servidor a propósito](#detener-un-servidor-a-propósito).

## Primera configuración

Rellene **Ajustes**, o envíe desde la línea de comandos al menos `host` y `admin_password`:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "client_port": 51515, "admin_password": "Admin-pass-2026", "admin_recipients": ["it@example.org"]}'
```

Las llamadas posteriores envían solo los campos que cambian. Let's Encrypt necesita que `host`
sea un nombre de dominio público válido que apunte al nodo. Ponga `lets_encrypt` a `true` solo
en ese caso, o la solicitud del certificado fallará.

El repositorio se crea en la primera configuración. Su contraseña se genera en la instalación y
se guarda en la copia de seguridad del módulo, así que una restauración la recupera junto con el
repositorio. Nadie necesita escribirla. El secreto que hay que guardar fuera del servidor es la
contraseña de la copia de seguridad del clúster: sin ella no se puede restaurar ninguna copia del
módulo. La copia del módulo contiene juntos el repositorio y su contraseña, así que cualquiera
que tenga la contraseña de la copia del clúster puede leer las copias de todos los equipos.

Solo necesita la contraseña del repositorio para abrirlo sin NS8, por ejemplo desde una copia
del volumen. Léala en el nodo:

```sh
runagent -m kopia1 grep KOPIA_PASSWORD secrets/kopia.env
```

Nunca cambia. Si se filtra, instale una instancia nueva y registre los equipos de nuevo.

Elija el host y el puerto de cliente antes del primer equipo. Ambos forman parte de la URL de
cada equipo registrado, así que el módulo se niega a cambiarlos mientras existan equipos.

El usuario de la interfaz web es siempre `admin`. La interfaz web de Kopia responde en
`https://<host>/`.

### Red

Los equipos se conectan al puerto de cliente, 51515 de forma predeterminada, no al 443. El
módulo lo abre en el cortafuegos de NS8. Si el servidor está detrás de NAT, redirija ese puerto
en el router. Los equipos solo abren conexiones salientes, así que no abra nada en ellos. Un
portátil en una red que solo permite 80 y 443 no puede hacer copias desde allí. Se pone al día
más tarde, y la alerta de copia atrasada cubre el hueco.

### Campos

| Campo | Página | Predeterminado | Valores permitidos |
| --- | --- | --- | --- |
| `host` | Ajustes | | un nombre de dominio completo |
| `lets_encrypt` | Ajustes | `false` | solo para la interfaz web de administración |
| `client_port` | Ajustes | 51515, o el siguiente libre | 1024 a 65535, libre en el nodo, fuera de 20000 a 45000 |
| `admin_password` | Ajustes | | 12 a 64 caracteres, con una mayúscula, una minúscula, un dígito y un símbolo. No se admiten letras con acento. El espacio se admite, pero no cuenta como símbolo |
| `snapshot_interval` | Políticas | 4 | horas entre instantáneas: 0, 1, 2, 4, 6, 8, 12 o 24. 0 significa solo manual |
| `keep_latest`, `keep_hourly`, `keep_daily`, `keep_weekly`, `keep_monthly` | Políticas | 10, 48, 14, 8, 12 | 0 a 1000 |
| `keep_annual` | Políticas | 2 | 0 a 100 |
| `compression` | Políticas | `zstd` | `none`, `zstd`, `zstd-fastest`, `zstd-better-compression`, `s2-default`, `pgzip` |
| `excludes` | Políticas | ninguna | una regla gitignore por línea, añadida a los patrones integrados: cachés, carpetas temporales, papelera, `node_modules`, archivos de intercambio de Windows, archivos de Windows bloqueados durante una sesión. Los patrones integrados se aplican siempre y las actualizaciones del módulo los mantienen al día |
| `verify_percent` | Políticas | 10 | 0 a 100 |
| `backup_repository` | Ajustes | `true` | `false` deja el repositorio fuera de la copia del clúster. Se ignora en modo S3 |
| `repository_backend` | Ajustes | `filesystem` | `filesystem` o `s3`, se define en la primera configuración y después queda fijo |
| `s3_endpoint` | Ajustes | | nombre de host del servicio S3 con un puerto opcional. `http://` desactiva TLS |
| `s3_region` | Ajustes | vacío | letras, dígitos y guiones |
| `s3_bucket` | Ajustes | | un bucket existente |
| `s3_prefix` | Ajustes | vacío | carpeta en el bucket. El módulo añade la `/` final si falta |
| `s3_access_key`, `s3_secret_key` | Ajustes | | solo escritura. Omítalas para conservar las guardadas |
| `s3_tls_verify` | Ajustes | `true` | `false` omite la comprobación del certificado |
| `s3_ca_pem` | Ajustes | vacío | PEM de la autoridad de certificación de un servicio S3 local |
| `cache_size_gb` | Ajustes | 10 | 1 a 1000 |
| `owner_alert_hours` | Alertas | 48 | 1 a 8760 |
| `admin_alert_hours` | Alertas | 96 | 1 a 8760, mayor que `owner_alert_hours` |
| `admin_recipients` | Alertas | ninguno | direcciones de correo |
| `alert_sender` | Alertas | `noreply@<host>` | una dirección de correo |
| `alert_language` | Alertas | `en` | en, fr, it, de, es, pt, pt_BR, eu |

El esquema completo está en
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

### Comprobación de integridad

La comprobación de integridad semanal se ejecuta los domingos a las 03:00. Siempre comprueba el
índice y que existan todos los packs, y después descarga y comprueba la parte de los datos
definida en la página Políticas. Con 10 %, todo el repositorio se vuelve a leer en unos meses.
Con 0 % no se lee ningún dato y la corrupción silenciosa pasa desapercibida. Una comprobación se
detiene tras 6 días y 23 horas: la página Estado la muestra entonces como no terminada, sin
correo de error, y conviene reducir la proporción.

## Almacenamiento S3

De forma predeterminada, el repositorio está en el volumen `kopia-repository`, en el disco del
nodo. En modo S3 está en un bucket y el nodo solo conserva el volumen `kopia-cache`. Los equipos
no notan ninguna diferencia: hablan con el mismo servidor, por el mismo puerto, con el mismo
certificado.

Elíjalo cuando el disco del nodo sea pequeño o caro de ampliar, por ejemplo en un VPS, o cuando
un servidor S3 local ya proporcione el almacenamiento, como RustFS, Garage, Ceph o un NAS.

El almacenamiento se elige la primera vez que se guardan los Ajustes y después no se puede
cambiar desde la interfaz. La URL S3 también aparece en gris. Solo las claves siguen siendo
editables. Un bucket o un prefijo nuevo no contiene ningún repositorio, y guardarlo dejaría a los
equipos con un servidor vacío mientras sus instantáneas se quedan en el sitio anterior. El módulo
rechaza un sitio vacío cuando ya existe un repositorio. Los datos deben trasladarse antes, con
el servidor detenido para la última pasada.
Para mover un repositorio existente, siga [Mover el repositorio a mano](#mover-el-repositorio-a-mano).
Los mismos pasos lo mueven de un bucket a otro: ejecute `sync-to s3` hacia el bucket nuevo.

Desde la línea de comandos:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
```

Cree primero el bucket en el proveedor. El módulo no lo crea. Elija uno en la misma región que
el nodo: cada blob de cada copia pasa por ese enlace. Un prefijo permite que varios servidores
compartan un bucket. Las claves se guardan en los secretos del módulo y se incluyen en la copia
del clúster. Necesitan permisos de lectura, escritura, listado y borrado en el bucket.

En Ajustes, elija **Bucket S3, el nodo solo guarda una caché** y rellene una sola URL con el
host, el bucket y la carpeta, por ejemplo `s3.example.org/kopia-backups/kopia1`, como el
formulario S3 de la copia del clúster. Después, las dos claves y el tamaño de la caché. La región
y las opciones de certificado están en **Avanzado**.

Escriba el endpoint del proveedor y después el bucket. Algunas consolas muestran también un host
que empieza por el nombre del bucket, como `kopia-backups.s3.rbx.io.cloud.ovh.net`: no lo use, el
módulo no puede distinguir ahí el bucket del host.

- OVHcloud: tome el **Endpoint** del bucket, `s3.rbx.io.cloud.ovh.net` para Roubaix, y escriba
  `s3.rbx.io.cloud.ovh.net/kopia-backups`.
- Contabo: la columna **Bucket URL** (URL del bucket) ya tiene el formato correcto, como
  `https://eu2.contabostorage.com/kopia-backups` para Europa. Cópiela tal cual.

Para un servidor local con un certificado autofirmado, pegue su autoridad de certificación en
**Avanzado**.
Desactivar la comprobación del certificado también funciona, pero cualquiera que esté en el
camino puede entonces leer las claves. Un endpoint que empieza por `http://` desactiva TLS:
úselo solo en una red de confianza.

Cosas que conviene saber antes de elegirlo:

- La copia de cada equipo está limitada por la velocidad de subida del nodo. La caché acelera las
  lecturas, no las escrituras. Varias primeras copias a la vez comparten el mismo enlace.
- Si el bucket no responde, las copias fallan. La página Estado lo muestra y los administradores
  reciben un correo, y después otro cuando vuelve.
- Una restauración completa va a la velocidad de descarga del bucket. Un archivo o una carpeta se
  recuperan rápido.
- El mantenimiento y la comprobación de integridad leen blobs. Algunos proveedores facturan ese
  tráfico.
- El bucket es el único lugar donde están las copias de seguridad. Prefiera un proveedor con varias
  zonas, o active el versionado en el bucket. El módulo todavía no gestiona Object Lock.
- La contraseña del repositorio abre el bucket. Guarde una copia fuera del servidor.
- Contabo Object Storage estaba limitado a unos 80 Mbit/s en el momento de escribir esto. Una
  primera copia de 1 TB tarda entonces unas 30 horas. Consulte el límite actual con el proveedor.

Una caché mayor, definida en Ajustes, significa menos descargas del bucket. Está en el disco del
nodo. La página Estado muestra el uso de ese disco en lugar del disco del repositorio, y los
correos de disco de las [Alertas](#alertas) se refieren también a ese disco.

### Mover el repositorio a mano

Esto mueve un repositorio local a un bucket, o al revés. Es el mismo repositorio, con el mismo ID
y la misma contraseña, así que el historial se mantiene y los equipos no necesitan un script
nuevo. Se hace en dos pasadas para que el servidor esté detenido solo unos minutos. Sustituya
`kopia1`, el bucket y el endpoint por los suyos, y ponga las claves en el entorno de los
comandos. Añada a cada comando de Kopia las opciones que necesite su servicio: `--disable-tls`
para un endpoint `http://`, `--region=...`, o `--disable-tls-verification` para un certificado
autofirmado.

1. Con el servidor en marcha, copie el repositorio. Esta es la parte larga, las copias continúan.

   ```sh
   runagent -m kopia1 podman exec -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       kopia-server kopia repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8
   ```

2. Detenga el servidor y los temporizadores.

   ```sh
   runagent -m kopia1 systemctl --user stop kopia-check.timer kopia-verify.timer kopia-server.service
   ```

3. Copie lo que ha cambiado desde el paso 1. Es rápido. Ejecútelo en un contenedor de un solo
   uso, ya que el servidor está detenido:

   ```sh
   runagent -m kopia1 sh -c 'podman run --rm --env-file secrets/kopia.env \
       -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       -v kopia-repository:/repo -v kopia-config:/app/config -v kopia-cache:/app/cache \
       --entrypoint kopia $KOPIA_IMAGE repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8 --delete'
   ```

4. Conecte el servidor al bucket, con el mismo contenedor de un solo uso y
   `repository connect s3 --bucket=kopia-backups --prefix=kopia1/ --endpoint=s3.example.org
   --override-username=server --override-hostname=kopia` como comando. Después arranque el
   servidor:

   ```sh
   runagent -m kopia1 systemctl --user start kopia-server.service
   ```

5. Guarde los ajustes S3, con las claves. El módulo comprueba que el servidor en marcha ya usa el
   bucket, acepta el cambio y vuelve a arrancar los temporizadores.

   ```sh
   api-cli run module/kopia1/configure-module --data '{"repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
   ```

6. Compruebe las instantáneas, y vacíe el volumen antiguo solo cuando confíe en el bucket.

   ```sh
   runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
   ```

La vuelta sigue los mismos pasos con `sync-to filesystem --path=/repo/data` y
`connect filesystem --path=/repo/data`, sin las claves, y después se guarda con
`"repository_backend": "filesystem"`. Compruebe antes que el disco local tiene espacio para todo
el repositorio. Una instancia creada en modo S3 aún no tiene la carpeta `data` en su volumen, así
que créela antes del paso 1:

```sh
runagent -m kopia1 podman exec kopia-server mkdir -p /repo/data
```

## Registrar un equipo

### 1. Instalar el cliente Kopia

Siga la guía de instalación de Kopia: <https://kopia.io/docs/installation/>. Use la misma versión
que el servidor cuando sea posible (0.23.1 actualmente).

| Sistema | Instalación | Qué necesita el script del módulo |
| --- | --- | --- |
| Windows | KopiaUI ([guía](https://kopia.io/docs/installation/#windows-gui-installation)) o `winget install -e --id Kopia.KopiaUI` | nada: el script instala KopiaUI con winget si falta. Sin winget, instale antes KopiaUI |
| Escritorio Linux | KopiaUI desde los [repositorios APT o RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | nada en Debian, Ubuntu y Fedora: el script añade el repositorio de Kopia e instala KopiaUI con sudo. En otros sistemas, KopiaUI. Solo con el comando `kopia`, use el script de servidor Linux |
| Servidor Linux | `kopia` desde los [repositorios APT o RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | una sesión de usuario de systemd y lingering (`loginctl enable-linger <user>` como root si el script no puede activarlo). En Debian, Ubuntu y Fedora el script instala `kopia` con sudo. En otros sistemas necesita `kopia` en el PATH |
| macOS | KopiaUI ([guía](https://kopia.io/docs/installation/#macos-gui-installer)) o `brew install kopiaui` | nada si Homebrew está instalado: el script instala KopiaUI con él. Si no, KopiaUI en `/Applications`. El script de servidor Linux no funciona en macOS |

KopiaUI y la CLI comparten el mismo archivo de configuración, así que KopiaUI muestra un equipo
registrado por el script.

El equipo descarga el script de GitHub, en la etiqueta de la versión del módulo:
`scripts/enroll.sh` o `scripts/enroll.ps1` en <https://github.com/stephdl/ns8-kopia>. Debe poder
alcanzar `raw.githubusercontent.com`, y los servidores de descarga de Kopia cuando instala Kopia.

### 2. Crear la cuenta del equipo

En la página **Equipos**, haga clic en **Añadir un equipo** y rellene:

- **Nombre de usuario** y **Nombre de host**: la identidad Kopia del equipo, `user@host`. Letras
  minúsculas, dígitos, punto, guion y guion bajo. Use una cuenta por equipo, por ejemplo
  `accounting@pc-accounting-01`.
- **Correo del propietario (opcional)**: esta persona recibe el primer correo cuando el equipo
  deja de hacer copias.

Haga clic en **Añadir**. Cuando el nombre aún tiene instantáneas de un equipo quitado, un aviso
da su número y sus fechas, y el botón pasa a ser **Añadir y conservar las instantáneas**. Haga
clic en él para dárselas a propósito al equipo nuevo, o elija otro nombre.

La página muestra entonces el comando de registro, con tres pestañas: Windows (PowerShell),
Linux y macOS (escritorio), en shell, y Servidor Linux (shell, para un equipo sin KopiaUI).
**Cópielo ahora**: contiene la contraseña del equipo y se muestra una sola vez. Más adelante,
**Datos de conexión** muestra la URL, la huella del certificado y la identidad, sin la
contraseña. Para volver a obtener un script, restablezca la contraseña.

No ponga nunca el script en una GPO ni en Intune en texto claro. Cualquiera que lo lea puede leer
y restaurar las copias de ese equipo.

### 3. Ejecutar el script en el equipo

Envíe el script con la [guía del usuario](user-guide.md), o ejecútelo usted mismo. Debe
ejecutarse con el usuario propietario de los archivos, en la sesión de ese usuario. No como
administrador, root ni SYSTEM: la configuración y la contraseña acabarían en otro perfil, y
KopiaUI en la sesión del usuario no vería nada.

- Windows: abra PowerShell con el usuario, pegue el comando y pulse Intro.
- Linux y macOS de escritorio, servidor Linux: abra un terminal con el usuario, pegue el comando
  y pulse Intro. En fish, escriba primero `sh` y después pegue. Cuando el script instala Kopia en
  Linux, sudo pide la contraseña del usuario. En macOS usa Homebrew, sin sudo.
  Si el usuario no tiene permisos de sudo, instale antes el paquete usted mismo: `kopia-ui` en un
  escritorio, `kopia` en un servidor. El script ya no necesita sudo. Ejecútelo igualmente con el
  usuario.
- Servidor Linux: inicie sesión con el usuario por SSH o en la consola. `su - <user>` y
  `sudo -u <user>` no abren ninguna sesión de usuario de systemd, así que el script se detiene con
  "No systemd user session" antes de añadir el temporizador.

Un paso fallido detiene el resto del script pero deja el terminal abierto, así que el error sigue
en pantalla.

Un comando pegado queda en el historial del shell del usuario, contraseña incluida: PowerShell,
`~/.bash_history` o `~/.zsh_history`. Trate ese historial como el propio script. Si puede haberse
filtrado, restablezca la contraseña del equipo.

El script se conecta a `https://<host>:<client port>`, fija la huella del certificado del módulo
y guarda la contraseña en el almacén de claves del sistema operativo (o en la carpeta de
configuración de Kopia en un Linux sin almacén de claves).

El certificado del módulo está autofirmado para 10 años. Los equipos fijan su huella e ignoran
sus fechas, así que su caducidad no detiene las copias.

En un equipo de escritorio no toma ninguna instantánea, y solo un KopiaUI en ejecución las toma.
El script detiene KopiaUI antes de conectar, porque KopiaUI lee sus ajustes solo al arrancar.
Después activa **Launch At Startup** (iniciar al arrancar) y arranca KopiaUI de nuevo. En un
Linux sin sesión gráfica, el usuario arranca KopiaUI desde el menú del escritorio. Vaya al
paso 4.

En un servidor Linux copia todo el directorio personal. Añade un temporizador de usuario de
systemd `kopia-snapshot.timer` con el intervalo de la política (ninguno en modo manual), y activa
lingering para que siga funcionando tras cerrar la sesión. El intervalo queda escrito en el
temporizador: después de cambiarlo en la página Políticas, restablezca la contraseña del
servidor y ejecute el script nuevo.

El temporizador copia solo el directorio personal. Una carpeta que añada a ese equipo en la
página Equipos no se copia nunca, así que queda con retraso. Para copiarla, programe su propio
`kopia snapshot create <folder>` en el servidor.

Volume Shadow Copy en Windows necesita derechos de administrador. El script predeterminado se
ejecuta con el usuario y copia los archivos del usuario. Para una copia del equipo completo,
regístrelo en una sesión elevada con una cuenta dedicada.

### 4. Añadir las carpetas de un equipo de escritorio

Un equipo de escritorio no puede elegir sus propias carpetas: **New Snapshot** (nueva
instantánea) en KopiaUI falla con acceso denegado, porque escribe una política y un equipo solo
lee sus políticas. Las añade usted.

En la página **Equipos**, haga clic en el equipo, o en el número de carpetas de la columna
**Carpetas**. Su página enumera las carpetas que copia y la fecha de su última instantánea. Para
añadir una, escriba su ruta absoluta tal como la ve el equipo, como `/home/anna/Documents` o
`C:\Users\anna\Documents`, y haga clic en **Añadir carpeta**. La carpeta recibe una política
propia que hereda de la global. Las rutas de Windows conservan sus barras invertidas. Para
cambiar un ajuste solo de esa carpeta, haga clic en **Editar en Kopia** e inicie sesión como
`admin`.

KopiaUI en el equipo ve la carpeta nueva en su siguiente actualización, en un plazo de 4 horas,
o de inmediato con el botón de actualizar de su pestaña **Snapshots** (instantáneas). Después
toma una instantánea de cada carpeta con el intervalo de la política mientras está en ejecución.
El servidor no puede iniciar una instantánea en un equipo: para tener una ahora mismo, el usuario
hace clic en **Snapshot Now** (crear instantánea ahora) junto a la carpeta en KopiaUI.

Una carpeta nueva no queda con retraso de inmediato. Cuenta a partir de la primera comprobación
horaria que la ve, así que el equipo dispone de todo el plazo del propietario para copiarla.

Cada carpeta muestra lo que el servidor sabe de ella, con estas etiquetas:

- **OK**: la carpeta tiene una copia y no tiene retraso. Una carpeta con errores de lectura no la
  muestra.
- **Con retraso** y **Con mucho retraso**: la última copia es más antigua que el plazo del
  propietario o el de los administradores.
- **Nunca copiada**: la carpeta aún no tiene ninguna copia, y todavía no tiene retraso. Cuando
  lo tiene, muestra **Con retraso** o **Con mucho retraso**. La columna **Última copia** sigue
  diciendo "Nunca copiada".
- **Desactivada**: la carpeta está apagada. Consulte **Desactivar** más abajo.
- **Reloj adelantado**: la carpeta tiene una copia con fecha futura. Consulte
  [Alertas](#alertas).
- Una etiqueta roja con el número de errores: la última copia omitió algunos archivos.

Los errores de lectura y el retraso se muestran juntos en la misma carpeta. La página muestra
además un aviso sobre la tabla cuando una carpeta tiene el reloj adelantado.

Cada carpeta tiene un menú con estas entradas:

- **Mostrar errores**: solo cuando la última instantánea de la carpeta no pudo leer algunos
  archivos. Enumera sus rutas y el motivo, incluidos los errores que una política ignora.
  Consulte [Alertas](#alertas) para saber qué hacer con ellos. En esa lista, **Excluir** deja una
  ruta fuera de las próximas copias, y **Excluir todo** deja fuera todas las rutas enumeradas.
- **Editar en Kopia**: cambiar un ajuste solo de esa carpeta.
- **Desactivar**: el equipo deja de copiar la carpeta y esta muestra **Desactivada**. Sus
  instantáneas siguen siendo restaurables y caducan según la retención. Una carpeta desactivada
  nunca tiene retraso. Un equipo con todas las carpetas desactivadas muestra **Desactivado** en
  las páginas Equipos y Estado. En una carpeta desactivada la entrada pasa a ser **Activar**, que
  vuelve a copiarla. La carpeta recibe entonces de nuevo todo el plazo del propietario antes de
  tener retraso.
- **Quitar**: se borran sus instantáneas y su política, y el equipo olvida la carpeta. El
  mantenimiento libera el espacio en uno o dos días. Esto no se puede deshacer. KopiaUI conserva
  su lista antigua de carpetas hasta su siguiente actualización: una instantánea tomada antes de
  ese momento recupera la carpeta. Para asegurarse, desactive primero la carpeta, deje que el
  equipo se actualice y después quítela.

Borrar solo la política en la interfaz web de Kopia no detiene las copias: KopiaUI sigue tomando
instantáneas de todas las carpetas que ya tienen una. El equipo aplica una eliminación en su
siguiente actualización, igual que una carpeta añadida.

El módulo abre el editor de políticas por su URL porque el formulario Policies (políticas) de la
interfaz web de Kopia rechaza los destinos `user@host:/path` en Kopia 0.23.1 (kopia/kopia#5815).

Una carpeta borrada en el equipo permanece aquí y queda con retraso: el servidor no puede
distinguirla de una carpeta que dejó de copiarse. Desactívela o quítela también aquí.

Copie las carpetas importantes, como una carpeta compartida de contabilidad, desde un servidor,
no desde el equipo de un usuario. El usuario de un equipo de escritorio puede detener KopiaUI o
excluir carpetas.

### 5. Comprobar

El equipo muestra **Nunca visto** en la página Equipos hasta su primera instantánea, y después
**OK**. Una carpeta muestra **OK** solo cuando tiene una copia, no tiene errores de lectura y no
tiene retraso.
El administrador ve las instantáneas de todos los equipos en la interfaz web de Kopia en
`https://<host>/`.

## Excluir archivos y carpetas

Una exclusión es una regla que indica a Kopia que omita ciertos archivos o carpetas. Durante una
instantánea, Kopia recorre la carpeta, y cuando un nombre coincide con una regla lo omite, con
todo lo que contiene si es una carpeta. Las reglas usan la sintaxis de gitignore, una regla por
línea:

- `*.iso` omite todos los archivos `.iso`, en cualquier lugar;
- `Downloads/` omite todas las carpetas llamadas `Downloads`, en cualquier nivel;
- `/Downloads/` omite solo la carpeta `Downloads` del nivel superior de la carpeta copiada;
- `**/.local/share/containers` omite esta ruta a cualquier profundidad.

Hay tres formas de excluir algo.

1. **Todos los equipos**: la página **Políticas** del módulo. **Mostrar los patrones
   integrados**, bajo el campo **Patrones excluidos**, enumera las reglas que el módulo aplica
   siempre, entre ellas `repository.config.kopia-password`, el archivo donde un cliente Linux
   guarda su contraseña. Es de solo lectura, y las actualizaciones del módulo la mantienen al
   día. Una regla integrada no se puede desactivar. Añada sus propias reglas en el campo
   **Patrones excluidos**, que empieza vacío. Por ejemplo, `**/*.iso` omite las imágenes de
   disco.
2. **Una carpeta**: en la página del equipo, haga clic en las exclusiones de una carpeta, o en
   **Exclusiones** en su menú. Elija **Una ruta de esta carpeta** y escriba el resto de la ruta,
   como `Videos` para `/home/anna/Videos`, para dejar fuera ese archivo o carpeta. O elija **Un
   nombre o patrón, en cualquier lugar de esta carpeta**, como `*.iso` o `node_modules`, para
   omitirlo a cualquier profundidad en esta carpeta. Las reglas de la primera forma se siguen
   aplicando además. Las demás carpetas del equipo no se ven afectadas.
3. **En el equipo**: un archivo `.kopiaignore` en la carpeta copiada, o en cualquier carpeta que
   haya dentro. Se aplica a su carpeta y a todo lo que contiene, además de las reglas de la
   página Políticas. Para un equipo que copia `C:\Users\anna\Documents`, el archivo va en esa
   carpeta, no en la carpeta personal que está por encima. Es la única forma que tiene el usuario
   de un equipo de excluir algo, ya que el equipo no puede cambiar sus políticas. La
   [guía del usuario](user-guide.md#dejar-archivos-fuera) se lo explica.

Kopia no suma las reglas de las políticas global, de equipo y de carpeta: la política más
específica que tenga una lista la usa sola. Por eso el módulo escribe la lista completa en cada
carpeta que tiene reglas propias: las reglas integradas, las de todos los equipos y después las
suyas. Las vuelve a escribir cada vez que guarda la página Políticas.

No edite la lista **Ignore Files** (ignorar archivos) del editor de políticas de Kopia, que se
abre con **Editar en Kopia**: el módulo la reescribe la próxima vez que se guarda. Una regla
añadida ahí por una versión anterior se incorpora a la carpeta en la primera actualización, y una
regla definida para todo el equipo pasa a cada una de sus carpetas. Esa regla aparece con una
etiqueta **Regla** y se conserva exactamente como estaba: solo se puede quitar. El módulo no
puede distinguir una regla antigua de todos los equipos que quedó en la política de una carpeta
de una definida para esa carpeta, así que la conserva como regla de la carpeta. Quítela ahí si ya
no la quiere.

En Windows, las reglas predeterminadas omiten además los archivos que Windows y las aplicaciones
en ejecución mantienen bloqueados durante una sesión. Kopia no puede leerlos sin una instantánea
de volumen, que necesita derechos de administrador, así que cada instantánea terminaría con
errores de lectura en ellos:

```
[nN][tT][uU][sS][eE][rR].[dD][aA][tT]*
[uU][sS][rR][cC][lL][aA][sS][sS].[dD][aA][tT]*
**/AppData/Local/Microsoft/Windows/WebCache/
**/AppData/Local/Microsoft/Windows/WebCacheLock.dat
**/AppData/Local/Packages/*/Settings/
**/AppData/Local/Packages/*/SystemAppData/
**/AppData/Local/Packages/**/EBWebView/
**/AppData/Local/Comms/UnistoreDB/
**/AppData/Roaming/kopia-ui/
```

Las dos primeras son las ramas del registro del usuario, `NTUSER.DAT` y `UsrClass.dat`, con sus
registros de transacciones. Una restauración recupera los archivos del perfil, no sus ajustes del
registro. Kopia distingue mayúsculas y minúsculas en las reglas, así que los corchetes cubren
ambos casos. Las demás son la caché del motor web de Windows, los ajustes y el registro privado
de cada aplicación de la Store, los datos WebView2 de aplicaciones de la Store como Teams y los
widgets, la base de datos local de la sincronización de Correo, Calendario y Contactos de
Windows, que Windows reconstruye desde el servidor, y el perfil de KopiaUI. Sirven para la copia
de un perfil y de `C:\Users`.

En Linux, las reglas predeterminadas omiten las capas de imagen de los contenedores rootless, que
el usuario no puede leer, y la caché de las aplicaciones Flatpak:

```
**/.local/share/containers/storage/overlay*/
**/.local/share/containers/storage/vfs*/
**/.local/share/docker/overlay2/
**/.local/share/docker/vfs/
**/.var/app/*/cache/
```

Los archivos de las capas de imagen pertenecen a los ID de usuario de los contenedores, así que
cada instantánea terminaría con errores de permisos. Los volúmenes de Podman y Docker siguen en
la copia, ya que contienen datos del usuario. Un volumen cuyos archivos pertenecen a un usuario
de contenedor sigue dando errores de permisos: exclúyalo en la página Políticas si no necesita
copia. Estas son las ubicaciones predeterminadas en todas las distribuciones. Un almacenamiento
movido con `XDG_DATA_HOME`, el `storage.conf` de Podman o el `data-root` de Docker necesita su
propia regla en la página Políticas.

**Ignore Well-Known Cache Directories** (ignorar los directorios de caché conocidos) está
activado de forma predeterminada: Kopia omite cualquier carpeta que contenga un archivo
`CACHEDIR.TAG`.

Una exclusión solo se aplica a las instantáneas siguientes. Los archivos ya guardados permanecen
en las instantáneas anteriores hasta que la retención las elimina.

## Gestionar equipos

### Reinstalar un equipo o sustituir un script filtrado

Haga clic en **Restablecer la contraseña** en el equipo, ejecute en él el script nuevo y después
borre el script. La contraseña antigua deja de funcionar de inmediato. La identidad no cambia,
así que el equipo encuentra sus instantáneas antiguas.

El script reinicia un KopiaUI en ejecución, para que tome la contraseña nueva. El script de
servidor Linux no necesita nada más: su temporizador lee la configuración nueva en la siguiente
instantánea.

### Quitar un equipo

**Quitar** elimina la cuenta. De forma predeterminada sus instantáneas y sus carpetas
permanecen en el repositorio. Un equipo añadido más tarde con el mismo `user@host` las encuentra de
nuevo y puede restaurarlas. Así se sustituye un equipo averiado. Marque **Borrar también
todas sus instantáneas** para eliminar las instantáneas y las carpetas. El propio equipo no puede
hacerlo, y el mantenimiento libera el espacio en uno o dos días.

### Restaurar archivos

El usuario restaura desde KopiaUI o con el comando `kopia`, consulte la
[guía del usuario](user-guide.md#restaurar-archivos). Un equipo solo ve sus propias instantáneas. El
administrador ve todos los equipos en la interfaz web de Kopia en `https://<host>/`, usuario
`admin`, y puede restaurar desde ahí.

## Alertas

`kopia-check` se ejecuta cada hora. Sin destinatarios administradores, solo los propietarios
reciben los correos de retraso, y nadie recibe los fallos de verificación ni los correos de
servidor, disco o almacenamiento S3. Los correos de servidor, disco y almacenamiento S3 esperan
entonces: salen en la primera comprobación posterior a definir un destinatario administrador, si
el problema persiste.

Cada carpeta se comprueba por separado. Una carpeta cuenta desde su última copia, o desde la
primera comprobación que la vio activada si es posterior. Así, una carpeta nueva, o reactivada,
dispone de todo el plazo antes de tener retraso. Una carpeta desactivada no cuenta nunca. La
carpeta con más retraso determina el estado del equipo. Un equipo que nunca ha hecho una copia
cuenta desde el día en que se creó su cuenta. Un equipo de escritorio sin carpetas no copia nada,
así que también recibe los correos de retraso. Un equipo con todas las carpetas desactivadas no
tiene retraso nunca.

| Correo | Asunto (en inglés) | Se envía a | Cuándo |
| --- | --- | --- | --- |
| Retraso, propietario | `Backup late: <machine>` | correo del propietario del equipo | una carpeta alcanza el plazo del propietario (48 h de forma predeterminada) |
| Retraso, administradores | `Backup late: <machine>` | destinatarios administradores | una carpeta alcanza el plazo de los administradores (96 h de forma predeterminada) |
| Vuelta a la normalidad | `Backup back to normal: <machine>` | el propietario y los administradores, cada uno solo si recibió un correo de retraso | ya no hay ninguna carpeta con retraso para el propietario: una copia nueva, o la carpeta con retraso se desactivó o se quitó |
| Copia con errores | `Backup with errors: <machine>` | propietario y destinatarios administradores | la copia más reciente de una carpeta no pudo leer algunos archivos |
| Errores resueltos | `No backup errors anymore: <machine>` | propietario y destinatarios administradores | ninguna carpeta activada tiene ya errores en su copia más reciente: una copia limpia, o la carpeta se desactivó o se quitó |
| Verificación fallida | `Backup verification failed on <host>` | destinatarios administradores | la comprobación de integridad semanal encuentra errores |
| Almacenamiento S3 inaccesible | `S3 storage unreachable on <host>` | destinatarios administradores | en modo S3, la comprobación horaria no puede leer el bucket |
| Almacenamiento S3 de nuevo accesible | `S3 storage back on <host>` | destinatarios administradores | el bucket vuelve a responder |
| Servidor caído | `Kopia server down on <host>` | destinatarios administradores | el servidor Kopia no responde |
| Servidor de nuevo operativo | `Kopia server back on <host>` | destinatarios administradores | el servidor vuelve a responder |
| Disco casi lleno | `Backup disk almost full on <host>` | destinatarios administradores | el disco del repositorio está lleno al 85 % |
| Disco normal | `Backup disk back to normal on <host>` | destinatarios administradores | ese disco vuelve a estar por debajo del 80 % |
| Disco de caché casi lleno | `Cache disk almost full on <host>` | destinatarios administradores | en modo S3, el disco de la caché local está lleno al 85 % |
| Disco de caché normal | `Cache disk back to normal on <host>` | destinatarios administradores | ese disco vuelve a estar por debajo del 80 % |
| Prueba | `Kopia test mail from <host>` | la dirección escrita en la página Alertas | el administrador hace clic en "Enviar correo de prueba" |

Un correo de retraso enumera las carpetas con retraso con su última copia, primero las nuevas y
después las demás. El correo de los administradores da además la dirección del propietario.
Muestra 10 carpetas como máximo y después el número de las restantes. Sale un correo cuando una
carpeta empieza a tener retraso, nunca uno por ejecución. Si otra carpeta empieza a tener retraso
mientras el equipo aún lo tiene, el propietario y los administradores reciben cada uno un correo
nuevo, no antes de 24 horas después del último. Un equipo que pasa del nivel de administradores
al nivel de propietario no recibe ningún correo. Si una carpeta vuelve a alcanzar más tarde el
nivel de administradores, estos reciben un correo nuevo. Después de un correo sobre el equipo
completo, que nunca había hecho copias, las carpetas que sigan con retraso en su primera copia no
reciben ningún correo nuevo.

Una copia con fecha de más de 1 hora en el futuro se debe a un reloj erróneo en el equipo. No
cuenta: cuenta la copia anterior, y el correo de retraso lo indica junto a la carpeta. Esto dura
hasta que llegue esa fecha, así que borre esa instantánea en la interfaz web de Kopia. Corrija
antes el reloj del equipo. La carpeta muestra una etiqueta **Reloj adelantado** en la página del
equipo, con un aviso que dice lo mismo.

La primera comprobación después de actualizar a la versión 1.6.0 o posterior registra las carpetas con retraso.
Un equipo que ya recibió sus correos de retraso no recibe ninguno nuevo, tampoco por una carpeta
que nunca se copió: cuenta desde la última copia del equipo, o desde su fecha de creación, como
antes. Un equipo con una carpeta con retraso que la versión anterior no detectó, porque otra
carpeta estaba al día, recibe sus correos de retraso en esa comprobación.

El propietario y los administradores son independientes. Si el smarthost rechaza la dirección del
propietario, los administradores reciben igualmente su correo, y a la inversa. Un correo
rechazado se vuelve a intentar en cada comprobación horaria, solo para el propietario o los
administradores que no lo recibieron. Un propietario que además es destinatario administrador
recibe un solo correo de vuelta a la normalidad. Para un equipo sin dirección de propietario, el
correo de retraso del propietario sale cuando se define una.

Un correo rechazado solo para algunos destinatarios llega igualmente a los demás. Las direcciones
rechazadas quedan en el registro de `kopia-check`, y los administradores no vuelven a recibir ese
correo. Un propietario que además es destinatario administrador es la excepción: si se rechazó la
dirección del propietario, se vuelve a intentar con el propietario en la siguiente comprobación.
Muchos smarthosts aceptan primero un correo y lo devuelven más tarde. El módulo no puede ver esa
devolución: revise el smarthost.

Una copia que omite archivos sigue contando como copia. Un archivo abierto en otro programa, una
carpeta sin permiso de lectura o un Mac sin acceso total al disco provocan esos errores. El equipo
muestra entonces una etiqueta roja de errores en la página Equipos, en lugar del OK verde. Un
estado Con retraso o Con mucho retraso permanece a su lado. Un clic en la etiqueta abre las
carpetas del equipo, o directamente los errores cuando solo una carpeta los tiene. "Mostrar
errores" en el menú de una carpeta enumera cada archivo y el motivo, con un cuadro de búsqueda.
Solo cuenta la copia más reciente de cada carpeta, y una carpeta desactivada no cuenta. Un archivo
que falla en todas las copias mantiene el equipo con errores hasta que se excluya o se corrija.
Consulte [Excluir archivos y carpetas](#excluir-archivos-y-carpetas).

Cuando el servidor Kopia no responde, la comprobación primero lo espera, unos 2 minutos, para que
un reinicio normal no genere ningún correo. Si sigue sin responder, los administradores reciben un
correo. La comprobación entonces no mira nada más: los equipos, las carpetas y el bucket S3
conservan su estado hasta que el servidor vuelve a responder. Un servidor que está en ejecución
pero no responde también cuenta como caído. Los correos de servidor y de almacenamiento S3 se
reintentan en cada comprobación hasta que uno sale. Si se quitan todos los destinatarios
administradores después de ese correo, el módulo olvida que se envió, y no sale ningún correo de
recuperación.

La comprobación de disco lee el volumen `kopia-repository`, o el volumen `kopia-cache` en modo S3.
En un disco adicional lee ese disco. Se ejecuta incluso con el servidor caído. Usa el porcentaje
que muestra la página Estado, redondeado a un decimal. El correo de recuperación espera hasta que
el disco esté por debajo del 80 %, así que un disco que oscila en torno al 85 % no envía un correo
cada hora. Un disco que la comprobación no puede leer no envía nada y conserva su estado. Los
correos de disco se reintentan en cada comprobación hasta que uno sale, igual que los del
servidor. No sale ningún recordatorio mientras el disco siga lleno: la comprobación lo anota en el
registro cada hora.

Los correos pasan por el smarthost del clúster, en el idioma elegido en la página Alertas. Sin un
smarthost no sale ningún correo, y los estados siguen visibles en las páginas Equipos y Estado.

### Detener un servidor a propósito

Un servidor detenido a mano con `systemctl --user stop` sigue enviando su correo de caída, ya que
las copias fallan, y la siguiente actualización del módulo lo arranca de nuevo. Para detenerlo
durante mucho tiempo sin correos, desactívelo:

```sh
runagent -m kopia1 systemctl --user disable --now kopia.service
```

La comprobación horaria ya no envía nada para esta instancia, incluidos los correos de retraso.
Una actualización del módulo la deja detenida. Al guardar los ajustes de la instancia se activa y
arranca de nuevo.

## Copia de seguridad, restauración, clonación y traslado

La copia del módulo contiene la configuración, los secretos y el volumen `kopia-repository`, es
decir, el historial de todos los equipos. Elija un destino externo en la copia del clúster, como
S3, y ejecútela al menos una vez al día: una restauración pierde todas las instantáneas tomadas
desde la última copia. Los packs de Kopia no cambian una vez escritos, así que cada copia solo
envía los nuevos. El destino necesita el tamaño del repositorio, más los datos que Kopia ha
caducado mientras la copia del clúster aún los conserva. El mantenimiento de Kopia borra los packs
antiguos, pero restic los conserva hasta que la retención de la copia del clúster olvida la última
instantánea que los contiene. Una retención corta mantiene el destino cerca del tamaño del
repositorio. Una copia del clúster dedicada solo a esta instancia permite darle su propia
retención y destino.

Los equipos siguen haciendo copias mientras se ejecuta la copia del clúster. El mantenimiento de
Kopia queda en pausa durante ese tiempo y se reanuda después de la copia, o al cabo de 24 horas
cuando una copia falla.

**Respaldar el repositorio con la copia del clúster** en Ajustes está activado de forma
predeterminada. Desactívelo para dejar las instantáneas fuera de la copia del clúster, como el
pool de BackupPC. La copia del clúster contiene entonces los ajustes, los secretos, las cuentas
de equipo y las políticas de los equipos y sus carpetas, unos pocos kilobytes. Ya no pone en pausa
el mantenimiento de Kopia. El repositorio no tiene entonces ninguna copia fuera del nodo: si su
disco muere, se pierde el historial de todos los equipos.

La copia de seguridad no protege contra un atacante que sea root en el nodo: restic necesita
borrar en el destino para depurar, así que ese mismo acceso puede vaciarlo.

En modo S3 la copia del clúster no contiene nunca el repositorio, sea cual sea el ajuste: el
bucket es el repositorio. Contiene los ajustes, los secretos con las claves S3, las cuentas de
equipo y las políticas, unos pocos kilobytes. El mantenimiento de Kopia no se pone en pausa.
Envíe la copia del clúster a un proveedor distinto del del bucket, para que una sola avería o una
sola cuenta robada no se lleve ambos.

### Restaurar

La restauración en el mismo nodo o en otro da el mismo certificado, las mismas contraseñas y el
mismo repositorio. Las cuentas de equipo vuelven a partir de sus hashes guardados. Apunte el
nombre de host al nodo nuevo, y los equipos se reconectan con su configuración antigua y
conservan su historial.

Después de la restauración, el módulo recorre todas las instantáneas. A una instantánea que
terminó mientras la copia de seguridad copiaba el repositorio le pueden faltar datos en la
copia restaurada.
La comprobación lo indica en la página Estado y envía un correo a los administradores.

Un equipo que también se perdió se vuelve a registrar con el mismo `user@host`: restablezca su
contraseña en Equipos, ejecute el script nuevo y restaure sus archivos desde KopiaUI.

Una copia tomada con **Respaldar el repositorio con la copia del clúster** desactivado restaura un
repositorio vacío. El módulo crea uno nuevo con la misma contraseña, las cuentas de equipo con los
mismos hashes y las carpetas de cada equipo a partir de las políticas guardadas en la copia. Los
equipos se reconectan sin un script nuevo, ven sus carpetas en la siguiente actualización y
vuelven a copiarlo todo. Su historial anterior se pierde.

Una copia tomada antes de que el repositorio formara parte de la copia del módulo también restaura
un repositorio vacío, pero sin las carpetas: añádalas de nuevo en Equipos.

Un equipo de escritorio no empieza esta copia completa de inmediato. KopiaUI espera al siguiente
intervalo de instantánea de la política, 4 horas de forma predeterminada. Para hacer una copia
enseguida, el usuario hace clic en el botón de actualizar de la pestaña **Snapshots**
(instantáneas) y después en **Snapshot Now** (crear instantánea ahora) junto a cada carpeta.
Cuente con una carga elevada en la red y en el servidor mientras todos los equipos envían de
nuevo todos sus datos.

En modo S3 la instancia restaurada siempre queda detenida, en cualquier nodo, porque la original
puede seguir usando el bucket. Elimine la instancia original si aún está en ejecución y después
guarde los ajustes de la restaurada: se conecta al bucket y los equipos vuelven con su historial.

La restauración conserva el puerto de cliente. En un nodo donde lo ocupa otra instancia, la
instancia restaurada queda detenida. Elimine la otra instancia, guarde los ajustes de la
restaurada para arrancarla y después ejecute a mano la comprobación de instantáneas:

```sh
runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
```

### Clonar y trasladar

La clonación y el traslado copian también el volumen `kopia-repository`, así que el historial se
conserva, sea cual sea el ajuste de la copia. Un clon es una copia completa: mismo host, mismo
puerto de cliente, mismo certificado, mismas cuentas de equipo. En otro nodo arranca de inmediato.
En el mismo nodo el origen sigue ocupando el puerto y la ruta, así que el clon queda detenido.
Elimine la instancia antigua y después guarde los ajustes del clon para arrancarlo. Esta es la
forma de mover el repositorio a un disco adicional más grande. Los equipos siguen funcionando sin
ningún cambio.

Un traslado a otro nodo lo conserva todo en modo local. Los equipos llegan al servidor por su
nombre de host, así que apunte el registro DNS, o la redirección de puertos del router, al nodo
nuevo.

En modo S3 el clon usa el mismo bucket que el origen. Dos servidores no deben escribir nunca en el
mismo repositorio, así que el clon queda detenido en cualquier nodo. Elimine el origen y después
guarde los ajustes del clon para arrancarlo. Un traslado funciona igual: el núcleo elimina el
origen al final, y la instancia nueva queda detenida. Apunte el DNS al nodo nuevo y después guarde
los ajustes de la instancia nueva para arrancarla.

Una restauración, una clonación y un traslado desactivan Let's Encrypt, porque el DNS puede
seguir apuntando al nodo antiguo. Actívelo de nuevo en Ajustes cuando el nombre de host apunte
al nuevo.

## Desinstalación

```sh
remove-module --no-preserve kopia1
```

Esto borra el volumen del repositorio y todas las copias que contiene.

## Resolución de problemas

**Un equipo se queda en Nunca visto.** Un equipo de escritorio aún no tiene ninguna carpeta:
añada una en la página del equipo. O KopiaUI no está en ejecución en él: debe permanecer en la bandeja
del sistema, con **Launch At Startup** (iniciar al arrancar) marcado (el script lo marca). O el
equipo no alcanza el puerto de cliente: compruebe el cortafuegos de su red y la redirección de
puertos cuando NS8 está detrás de NAT. Un equipo suspendido o apagado tampoco toma ninguna
instantánea.

**KopiaUI dice acceso denegado en New Snapshot.** Es lo esperado. El equipo no puede crear
políticas. Añada la carpeta desde la página Equipos.

**Un equipo está en Desconocido.** El servidor Kopia no respondió a `list-clients`. Busque un
servicio fallido en la página Estado.

**Las instantáneas terminan con errores de permisos.** Una carpeta que el usuario no puede leer, a
menudo un volumen de contenedor o una carpeta de datos montada con bind mount en Linux, o una
carpeta protegida
en macOS. Exclúyala en la página Políticas, o en macOS conceda a KopiaUI acceso total al disco
(consulte la [guía del usuario](user-guide.md#macos)).

**La comprobación de integridad no terminó.** Se le acabó el tiempo. Reduzca la parte de los
datos en la página Políticas.

**El disco está lleno.** Los administradores recibieron `Backup disk almost full on <host>` al
85 %. Libere espacio fuera del volumen `kopia-repository`, o mueva el repositorio a un disco
adicional más grande (consulte [Clonar y trasladar](#clonar-y-trasladar)). No borre nunca a mano los
demás archivos de ese volumen: son las copias. Un disco lleno puede dañar un repositorio en
sistema de archivos.

Una retención menor en la página Políticas también ayuda, pero el espacio no se recupera hasta
pasados unos días. Kopia lo libera en su mantenimiento completo diario, con márgenes de seguridad
de un día entre los pasos.

Solo si el disco ya está lleno, borre `RESERVED-SPACE-delete-if-disk-full` en la raíz del volumen
`kopia-repository`. Este archivo de 1 GB da margen durante poco tiempo: libere más espacio
enseguida, los equipos vuelven a llenarlo. Solo existe si el volumen tenía más de 3 GB libres
cuando se creó.

En modo S3 el correo es `Cache disk almost full on <host>`. Se refiere al disco del nodo que
contiene la caché. Libere espacio en ese disco, o reduzca el tamaño de la caché en Ajustes.

**El servidor está caído.** Los administradores recibieron `Kopia server down on <host>`. Revise
la página Estado y después el registro de la comprobación horaria y del servidor:

```sh
runagent -m kopia1 systemctl --user status kopia.service kopia-server.service
journalctl _UID=$(id -u kopia1) SYSLOG_IDENTIFIER=kopia-check
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server
```

La comprobación anota `the Kopia server does not answer, kopia-server.service is <state>` cada
hora mientras dura. `active` significa que el servidor está en ejecución pero no responde.

**La instancia está detenida después de una restauración o una clonación.** Otra instancia del
nodo ocupa el puerto de cliente, o el repositorio está en un bucket S3 que el origen quizá use
todavía. Una actualización del módulo la deja detenida. Consulte
[Restaurar](#restaurar).

**Registros.** Abra la página Registros del sistema de cluster-admin y filtre por la instancia.
El estado de los servicios:

```sh
runagent -m kopia1 systemctl --user status kopia-server kopia-check.timer kopia-verify.timer
```

Cada línea de la instancia lleva el uid de su usuario: el agente, los temporizadores y el servidor
Kopia. El segundo comando conserva solo el servidor:

```sh
journalctl _UID=$(id -u kopia1) -f
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server -f
```

Muestra el arranque del servidor, cada sesión que abre un equipo (`starting session for user
"anna@laptop" from <address>`) y los errores del propio servidor. No muestra lo que ocurre en un
equipo: un error de lectura, una instantánea fallida o una contraseña rechazada se quedan en el
equipo, en la salida de KopiaUI o de `kopia`. Un inicio de sesión rechazado no deja ninguna línea
en el servidor. Los errores de lectura de la última instantánea de cada carpeta están en la página
del equipo.

Cuando falla una acción del módulo, el error de Kopia está en el primer comando, en las líneas de
`agent@kopia1`, no en las líneas del servidor.
