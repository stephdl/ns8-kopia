# ns8-kopia

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

Un servidor de repositorio [Kopia](https://kopia.io) para [NethServer 8](https://github.com/NethServer/ns8-core).
Sus equipos Windows, Linux y macOS hacen copias de seguridad en NS8 con el cliente Kopia o con
KopiaUI. El módulo añade lo que le falta a Kopia: cuentas de equipo gestionadas desde la
interfaz, políticas de copia centralizadas, un estado por equipo y alertas por correo cuando un
equipo deja de hacer copias.

Una instancia sirve a una sola empresa: las ACL mantienen separados los equipos dentro de un
mismo repositorio. Ejecute varias instancias en un nodo solo para alojar a varios clientes, cada
uno con su propio repositorio, contraseña, disco y puerto.

```mermaid
flowchart LR
    M["Machines<br/>KopiaUI or kopia CLI"] -- "HTTPS gRPC :51515<br/>pinned certificate" --> K
    A[Admin browser] -- "https://host/" --> T["Traefik :443"] --> K
    subgraph NS8["NS8 node"]
        T
        K["Kopia server<br/>rootless pod"] --- V[("repository<br/>in the module backup")]
    end
```

Los equipos se conectan directamente a Kopia por su propio puerto, 51515 de forma
predeterminada, no a través de Traefik. Cada equipo tiene su propia cuenta y solo ve sus propias
instantáneas. No puede borrarlas ni cambiar sus políticas. El administrador elige qué copia
cada equipo de escritorio.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): configurar el módulo, registrar equipos,
  alertas, copia de seguridad y restauración, resolución de problemas.
- [Guía del usuario](docs/es/user-guide.md): para la persona que usa el equipo. Ejecutar el script,
  mantener KopiaUI en ejecución, dejar archivos fuera, restaurar.
- [Arquitectura](docs/es/architecture.md): red, estado del módulo, control de acceso,
  temporizadores y acciones.
- [Desarrollo](docs/es/development.md): pruebas, lint y traducciones.

## Inicio rápido

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `kopia1`. Después, rellene
la página Ajustes, o bien:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "admin_password": "Admin-pass-2026"}'
```

Let's Encrypt necesita que `host` sea un nombre de dominio público válido que apunte al nodo.
Ponga `lets_encrypt` a `true` solo en ese caso, o la solicitud del certificado fallará.

La contraseña del repositorio se genera en la instalación y se guarda en la copia de seguridad
del módulo, junto al repositorio que abre. Cualquiera que tenga la contraseña de la copia de
seguridad del clúster puede leer las copias de todos los equipos. Guarde esa contraseña fuera
del servidor, y entréguela solo a quien pueda leerlas.

El repositorio se incluye en la copia de seguridad del clúster de forma predeterminada. Para que
el destino de la copia siga siendo pequeño, desactive **Respaldar el repositorio con la copia del
clúster** en Ajustes: la copia conserva entonces solo los ajustes, las cuentas de equipo y sus
carpetas, y una restauración empieza un historial nuevo. Consulte la guía del administrador.

El repositorio también puede estar en un bucket S3, en un proveedor en la nube o en un servidor
local como RustFS. El nodo guarda entonces solo una caché. Elíjalo la primera vez que guarde los
Ajustes: después no se puede cambiar desde la interfaz. Consulte
[almacenamiento S3](docs/es/admin-guide.md#almacenamiento-s3).

Elija el host y el puerto de cliente antes del primer equipo: no se pueden cambiar mientras
existan equipos. Después, instale Kopia en cada equipo y añádalo en la página Equipos, que da el
comando de registro que hay que ejecutar en él. Consulte
[Registrar un equipo](docs/es/admin-guide.md#registrar-un-equipo).

## Limitaciones conocidas

- Los perfiles de notificación nativos de Kopia verifican el certificado del servidor SMTP y no
  tienen ninguna opción para omitir la verificación. Fallan contra un smarthost con un
  certificado autofirmado. Las alertas del módulo no dependen de ellos.
- Las acciones de política (`--before-snapshot-root-action`) no se ejecutaron en modo servidor
  en mis pruebas.
- Kopia es más joven que restic o Borg. Se han notificado al proyecto original casos raros de
  corrupción del repositorio. La comprobación semanal `kopia content verify` lee la proporción
  de blobs definida en Políticas, 10 % de forma predeterminada.
- El módulo no puede obligar a un equipo a hacer una copia. Solo detecta cuando uno deja de
  hacerlas.
