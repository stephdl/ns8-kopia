# Desarrollo

[English](../development.md) · [Français](../fr/development.md) · **Español** · [Italiano](../it/development.md) · [Deutsch](../de/development.md)

Cómo probar y comprobar ns8-kopia, para desarrolladores. El funcionamiento interno del módulo se
describe en [arquitectura](architecture.md).

## Pruebas

Las pruebas Robot Framework de [tests/](../../tests/) se ejecutan en CI en un nodo NS8 recién
instalado, un archivo por tema. El nodo instala y configura el módulo y después actúa como su
propio cliente: ejecuta el script de registro de escritorio en un contenedor de kopia, hace una
copia de 150M de datos aleatorios y la restaura con una suma de comprobación. Las pruebas
también comprueban que un equipo no puede borrar sus instantáneas, que el servidor aplica la
retención, que cada patrón excluido integrado omite sus archivos en una instantánea real, que se
informa de los errores de lectura, las carpetas de un equipo, el restablecimiento de la
contraseña y la salida de registro cifrada. Una segunda instancia se ejecuta en modo S3 contra
un servidor RustFS local: copia y restauración a través del bucket, el bloqueo del backend,
claves erróneas y un bucket inaccesible. Una última batería hace la copia de seguridad de ambas
instancias con la copia del clúster, las elimina y las restaura: la local arranca sola, la S3
espera detenida, incluso después de una actualización, hasta que se guardan sus ajustes. Después
eliminan los módulos.

La CI ejecuta la batería dos veces. El escenario de instalación parte de la imagen que se está
probando. El escenario de actualización instala la versión publicada en la forja de stephdl,
hace la copia de un equipo con ella, la actualiza a la imagen que se está probando y comprueba
que los ajustes, la cuenta del equipo, su carpeta y su instantánea sobreviven antes de ejecutar
el resto de la batería.

El script de servidor Linux no está cubierto: su temporizador de usuario de systemd necesita una
sesión de inicio real. Pruébelo a mano en un equipo Linux.

### Comprobaciones

`.github/workflows/checks.yml` ejecuta tres trabajos en cada pull request y en cada push a main. Las pruebas unitarias también se ejecutan en cada push antes de construir la imagen: cuando una falla, no se publica ninguna imagen. Los workflows contienen las versiones de las herramientas, que Renovate mantiene al día. Para ejecutar las comprobaciones a mano:

```
# Shell and Python lint: the scripts are found by their shebang
pip install shellcheck-py ruff
git grep -lIE '^#!.*(ba)?sh( |$)' | xargs shellcheck
git grep -lIE '^#!.*python' | xargs ruff check .

# UI lint, on Node 26
(cd ui && yarn install --immutable && yarn lint --no-fix --max-warnings 0)

# Unit tests, on Python 3.11
pip install pytest
pytest tests/unit
```

Las pruebas unitarias de [tests/unit/](../../tests/unit/) ejecutan el `kopia-check` real con datos de Kopia y correo simulados. Robot no las lee.
`test_restart.py` ejecuta `kopia-restart-server` y `update-module.d/20restart` con `systemctl` y `runagent` simulados.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués y euskera,
en `ui/public/i18n/<lang>/translation.json`. El README y las páginas de `docs/` están
traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y `docs/<lang>/`.
