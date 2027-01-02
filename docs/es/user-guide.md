# Guía del usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para la persona que usa un equipo cuyas copias se guardan en el servidor Kopia. Su
administrador le da un comando de registro y esta página.

Su equipo hace por sí solo las copias en el servidor, a intervalos fijos, mientras Kopia está en
ejecución. Usted solo ve sus propias copias. Nadie más que use el servidor puede verlas, salvo
el administrador.

## Ejecutar el comando de registro

Ejecute el comando una sola vez, con su propio usuario y en su propia sesión. No lo ejecute como
administrador, root ni SYSTEM: la copia quedaría configurada para otra cuenta y usted no vería
nada.

- **Windows**: abra PowerShell (no como administrador), pegue el comando y pulse Intro. Instala
  KopiaUI si falta.
- **Linux y macOS**: abra un terminal, pegue el comando y pulse Intro. Si su shell es fish,
  escriba primero `sh` y después pegue. En Debian, Ubuntu y Fedora instala KopiaUI si falta:
  sudo le pide su contraseña. En macOS instala KopiaUI con Homebrew cuando Homebrew está
  presente. Si no, instale primero KopiaUI desde
  <https://kopia.io/docs/installation/#macos-gui-installer>.
  En Linux, si no puede usar sudo, el comando se detiene y se lo indica. Pida al administrador de
  su equipo que instale el paquete `kopia-ui` y ejecute de nuevo el comando con su propio usuario.

El comando contiene una contraseña. No lo envíe nunca a nadie. Quien lo tenga puede leer sus
copias. La contraseña queda en el historial de su terminal. Si alguien más puede haberla leído,
pida a su administrador que la restablezca.

## Mantener KopiaUI en ejecución

En un equipo de escritorio, KopiaUI hace las copias. Sin KopiaUI no hay copia.

KopiaUI reside en la bandeja del sistema, los iconos pequeños junto al reloj. Después del
registro arranca oculto: haga clic en su icono para abrirlo. El script activa
**Launch At Startup** (iniciar al arrancar) en el menú del icono, de modo que KopiaUI vuelve a
arrancar en cada inicio de sesión. Déjelo activado. En Windows, el icono puede estar oculto
detrás de la flecha `^` junto al reloj.

Su administrador elige las carpetas que se copian. KopiaUI las muestra en su siguiente
actualización, en un plazo de 4 horas. Para verlas de inmediato, abra KopiaUI: en el menú del
icono, haga clic en la primera línea, **API Server** (servidor de la API). En la pestaña
**Snapshots** (instantáneas), haga clic en el botón de actualizar, arriba a la derecha. Si hace
clic usted mismo en **New Snapshot** (nueva instantánea), recibe un acceso denegado. Es lo
esperado: pida a su administrador que añada la carpeta.

KopiaUI copia cada carpeta según su propia programación, que se muestra bajo **Next Snapshot**
(siguiente instantánea). Para copiar una carpeta ahora mismo, haga clic en **Snapshot Now**
(crear instantánea ahora) en su línea.

Un equipo suspendido o apagado no hace copias. Un portátil hace copias desde cualquier lugar
desde el que alcance el servidor, también en casa. Su administrador recibe un correo cuando una
carpeta de su equipo lleva unos días sin copiarse, y puede que usted reciba uno antes.

El correo enumera las carpetas con retraso, con la fecha de su última copia. Encienda el equipo,
conéctelo a la red y deje KopiaUI en ejecución. Si una carpeta de la lista ya no existe en su
equipo, avise a su administrador: sigue con retraso hasta que la quite.
Si el propio servidor de copias se detiene, o su disco está casi lleno, su administrador recibe
un correo al respecto: usted no tiene que hacer nada.

Si el correo dice que una copia tiene fecha futura, el reloj de su equipo está mal. Ponga la
fecha y la hora correctas y avise a su administrador.

### Linux con GNOME

GNOME no tiene bandeja del sistema, así que KopiaUI se ejecuta sin forma de abrirlo. Ubuntu
incluye la extensión AppIndicator, que devuelve la bandeja. En Fedora, Debian y otros sistemas
con GNOME, instálela y actívela:

```sh
sudo dnf install gnome-shell-extension-appindicator   # Fedora, Rocky
sudo apt install gnome-shell-extension-appindicator   # Debian
# log out and back in, GNOME Shell only sees new extensions in a new session
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

### macOS

macOS impide que las aplicaciones lean las carpetas protegidas del directorio personal (Mail,
Mensajes, Safari, partes de `~/Library`, y Escritorio o Documentos cuando iCloud los sincroniza)
hasta que obtienen **Full Disk Access** (acceso total al disco). Sin él, las copias omiten esas
carpetas o terminan con errores. Todas las herramientas de copia excepto Time Machine necesitan
este permiso.

1. Abra System Settings (Ajustes del Sistema), Privacy & Security (Privacidad y seguridad),
   Full Disk Access (acceso total al disco) y active **KopiaUI**.
2. Reinicie KopiaUI.

El comando de registro ya hace que KopiaUI arranque en cada inicio de sesión.

### Servidor Linux

Inicie sesión con su propio usuario por SSH o en la consola antes de pegar el script, no con
`su` ni `sudo -u`: el temporizador necesita una sesión de usuario de systemd. El script de
servidor Linux copia todo su directorio personal con un temporizador de usuario de systemd,
`kopia-snapshot.timer`. Activa lingering, de modo que el temporizador sigue funcionando después
de cerrar la sesión.
Si el script no puede activarlo, pida a root que ejecute `loginctl enable-linger <user>`.
Compruebe el temporizador con:

```sh
systemctl --user list-timers kopia-snapshot.timer
```

El temporizador copia solo su directorio personal. Si su administrador añade otra carpeta, no se
copia y queda con retraso. Pregunte a su administrador cómo copiarla.

## Dejar archivos fuera

Su administrador puede dejar fuera una carpeta por usted, como `C:\Users\anna\Videos`: basta con
pedirlo. También puede hacerlo usted mismo. Ponga un archivo `.kopiaignore` en una carpeta
copiada, o en cualquier carpeta que haya dentro. Contiene una regla por línea, con la sintaxis
de gitignore:

```
*.iso
Downloads/
/Videos/
```

`*.iso` omite todos los archivos `.iso`, `Downloads/` omite todas las carpetas llamadas
`Downloads`, y `/Videos/` omite solo la carpeta `Videos` del nivel superior. El archivo se
aplica a su carpeta y a todo lo que contiene. Cuando su administrador copia
`C:\Users\anna\Documents`, el archivo va en esa carpeta `Documents`, no en `C:\Users\anna`.

Solo se aplica a las copias siguientes. Los archivos ya guardados permanecen un tiempo en las
copias anteriores.

## Restaurar archivos

En KopiaUI, abra **Snapshots** (instantáneas), elija una carpeta y después una fecha.
**Restore** (restaurar) copia los archivos de vuelta. **Mount** (montar) abre la copia como una
carpeta, para que pueda copiar archivos de ella con su gestor de archivos.

Restaure siempre en una carpeta nueva, nunca en una que ya exista. Kopia deja la carpeta
superior de una restauración en solo lectura y le pone fecha de 1970 (kopia/kopia#4324). Los
archivos que contiene conservan sus permisos y fechas. Si restaurara en `~/Images`, su
`~/Images` también quedaría en solo lectura.

Para obtener una carpeta normal, elija una de estas opciones:

- **Mount** (montar) la copia y copiar lo que necesite con su gestor de archivos. Las carpetas
  copiadas son normales.
- Restaurar en un archivo ZIP: escriba un destino que termine en `.zip`, como
  `~/restore-photos.zip`, y después extráigalo con su gestor de archivos.
- Desmarcar **Restore Permissions** (restaurar permisos) en las opciones de restauración. La
  carpeta se puede modificar, y los archivos pasan a ser legibles solo por usted.
- Restaurar como siempre y después volver a permitir la escritura en la carpeta:
  `chmod u+w ~/restore-photos`.

Desde la línea de comandos:

```sh
kopia snapshot list
kopia snapshot restore <snapshot id> /path/to/restore
```

## Equipo nuevo

Cuando se sustituya o reinstale su equipo, pida a su administrador un comando nuevo.

El script nuevo reinicia KopiaUI si está en ejecución, para que tome la contraseña nueva. En
Windows, Debian, Ubuntu y Fedora también instala KopiaUI si falta. Ejecútelo, y sus copias
anteriores vuelven a aparecer en KopiaUI.
