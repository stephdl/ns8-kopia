#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Alert mail texts. Each entry is (subject, body), formatted with str.format()."""

TEMPLATES = {
    "en": {
        "test": ("Kopia test mail from {host}",
                 "This test mail comes from the Kopia backup server {host}.\nAlert mails will reach you the same way."),
        "owner_late": ("Backup late: {machine}",
                       "The machine {machine} has not completed a backup to {host} for {hours} hours.\n"
                       "Last backup: {last}.\n\nPlease switch the machine on, connect it to the network and leave Kopia running."),
        "admin_late": ("Backup late: {machine} ({hours} h)",
                       "The machine {machine} has not completed a backup to {host} for {hours} hours.\n"
                       "Last backup: {last}.\nOwner: {owner}."),
        "back_ok": ("Backup back to normal: {machine}",
                    "The machine {machine} completed a backup to {host} again at {last}."),
        "snapshot_errors": ("Backup with errors: {machine}",
                            "The last backup of {machine} to {host} at {last} could not read some files or folders. Number of errors: {count}.\n"
                            "Part of the data is missing from this backup. Owner: {owner}.\n\n"
                            "The list of files in error is in the folders of the machine, on the Clients page."),
        "errors_cleared": ("No backup errors anymore: {machine}",
                           "No folder of {machine} on {host} has backup errors anymore."),
        "verify_failed": ("Backup verification failed on {host}",
                          "The periodic check of the backup repository of {host} found errors:\n\n{details}"),
        "storage_unreachable": ("S3 storage unreachable on {host}",
                                "The Kopia server {host} cannot reach its S3 bucket {bucket} on {endpoint}. Backups fail until it answers again.\nCheck the S3 service, the keys and the network."),
        "storage_back": ("S3 storage back on {host}",
                         "The Kopia server {host} reaches its S3 bucket {bucket} again. Backups can run."),
        "never": "never",
    },
    "fr": {
        "test": ("Mail de test Kopia depuis {host}",
                 "Ce mail de test vient du serveur de sauvegarde Kopia {host}.\nLes alertes vous parviendront de la même façon."),
        "owner_late": ("Sauvegarde en retard : {machine}",
                       "La machine {machine} n'a pas terminé de sauvegarde vers {host} depuis {hours} heures.\n"
                       "Dernière sauvegarde : {last}.\n\nAllumez la machine, connectez-la au réseau et laissez Kopia tourner."),
        "admin_late": ("Sauvegarde en retard : {machine} ({hours} h)",
                       "La machine {machine} n'a pas terminé de sauvegarde vers {host} depuis {hours} heures.\n"
                       "Dernière sauvegarde : {last}.\nPropriétaire : {owner}."),
        "back_ok": ("Sauvegarde revenue à la normale : {machine}",
                    "La machine {machine} a de nouveau terminé une sauvegarde vers {host} le {last}."),
        "snapshot_errors": ("Sauvegarde avec erreurs : {machine}",
                            "La dernière sauvegarde de {machine} vers {host} le {last} n'a pas pu lire certains fichiers ou dossiers. Nombre d'erreurs : {count}.\n"
                            "Une partie des données manque dans cette sauvegarde. Propriétaire : {owner}.\n\n"
                            "La liste des fichiers en erreur se trouve dans les dossiers de la machine, page Clients."),
        "errors_cleared": ("Plus d'erreur de sauvegarde : {machine}",
                           "Plus aucun dossier de {machine} sur {host} n'a d'erreur de sauvegarde."),
        "verify_failed": ("Échec de la vérification des sauvegardes sur {host}",
                          "La vérification périodique du dépôt de sauvegarde de {host} a trouvé des erreurs :\n\n{details}"),
        "storage_unreachable": ("Stockage S3 injoignable sur {host}",
                                "Le serveur Kopia {host} n'arrive pas à joindre son bucket S3 {bucket} sur {endpoint}. Les sauvegardes échouent tant qu'il ne répond pas.\nVérifiez le service S3, les clés et le réseau."),
        "storage_back": ("Stockage S3 de nouveau joignable sur {host}",
                         "Le serveur Kopia {host} joint de nouveau son bucket S3 {bucket}. Les sauvegardes peuvent reprendre."),
        "never": "jamais",
    },
    "it": {
        "test": ("Mail di prova Kopia da {host}",
                 "Questa mail di prova arriva dal server di backup Kopia {host}.\nGli avvisi ti arriveranno allo stesso modo."),
        "owner_late": ("Backup in ritardo: {machine}",
                       "La macchina {machine} non ha completato un backup verso {host} da {hours} ore.\n"
                       "Ultimo backup: {last}.\n\nAccendi la macchina, collegala alla rete e lascia Kopia in esecuzione."),
        "admin_late": ("Backup in ritardo: {machine} ({hours} h)",
                       "La macchina {machine} non ha completato un backup verso {host} da {hours} ore.\n"
                       "Ultimo backup: {last}.\nProprietario: {owner}."),
        "back_ok": ("Backup tornato normale: {machine}",
                    "La macchina {machine} ha di nuovo completato un backup verso {host} il {last}."),
        "snapshot_errors": ("Backup con errori: {machine}",
                            "L'ultimo backup di {machine} verso {host} il {last} non ha potuto leggere alcuni file o cartelle. Numero di errori: {count}.\n"
                            "Una parte dei dati manca in questo backup. Proprietario: {owner}.\n\n"
                            "L'elenco dei file in errore si trova nelle cartelle della macchina, pagina Client."),
        "errors_cleared": ("Nessun errore di backup: {machine}",
                           "Nessuna cartella di {machine} su {host} ha più errori di backup."),
        "verify_failed": ("Verifica dei backup fallita su {host}",
                          "Il controllo periodico del repository di backup di {host} ha trovato errori:\n\n{details}"),
        "storage_unreachable": ("Storage S3 non raggiungibile su {host}",
                                "Il server Kopia {host} non riesce a raggiungere il bucket S3 {bucket} su {endpoint}. I backup falliscono finché non risponde.\nControlla il servizio S3, le chiavi e la rete."),
        "storage_back": ("Storage S3 di nuovo raggiungibile su {host}",
                         "Il server Kopia {host} raggiunge di nuovo il bucket S3 {bucket}. I backup possono riprendere."),
        "never": "mai",
    },
    "de": {
        "test": ("Kopia-Testmail von {host}",
                 "Diese Testmail kommt vom Kopia-Backupserver {host}.\nWarnungen erreichen Sie auf dem gleichen Weg."),
        "owner_late": ("Sicherung überfällig: {machine}",
                       "Der Rechner {machine} hat seit {hours} Stunden keine Sicherung auf {host} abgeschlossen.\n"
                       "Letzte Sicherung: {last}.\n\nBitte schalten Sie den Rechner ein, verbinden Sie ihn mit dem Netz und lassen Sie Kopia laufen."),
        "admin_late": ("Sicherung überfällig: {machine} ({hours} h)",
                       "Der Rechner {machine} hat seit {hours} Stunden keine Sicherung auf {host} abgeschlossen.\n"
                       "Letzte Sicherung: {last}.\nBesitzer: {owner}."),
        "back_ok": ("Sicherung wieder normal: {machine}",
                    "Der Rechner {machine} hat am {last} wieder eine Sicherung auf {host} abgeschlossen."),
        "snapshot_errors": ("Sicherung mit Fehlern: {machine}",
                            "Die letzte Sicherung von {machine} auf {host} am {last} konnte einige Dateien oder Ordner nicht lesen. Anzahl der Fehler: {count}.\n"
                            "Ein Teil der Daten fehlt in dieser Sicherung. Besitzer: {owner}.\n\n"
                            "Die Liste der fehlerhaften Dateien steht in den Ordnern des Rechners auf der Seite Clients."),
        "errors_cleared": ("Keine Sicherungsfehler mehr: {machine}",
                           "Kein Ordner von {machine} auf {host} hat mehr Sicherungsfehler."),
        "verify_failed": ("Prüfung der Sicherungen fehlgeschlagen auf {host}",
                          "Die regelmäßige Prüfung des Sicherungs-Repositorys von {host} hat Fehler gefunden:\n\n{details}"),
        "storage_unreachable": ("S3-Speicher nicht erreichbar auf {host}",
                                "Der Kopia-Server {host} erreicht seinen S3-Bucket {bucket} auf {endpoint} nicht. Sicherungen schlagen fehl, bis er wieder antwortet.\nPrüfen Sie den S3-Dienst, die Schlüssel und das Netzwerk."),
        "storage_back": ("S3-Speicher wieder erreichbar auf {host}",
                         "Der Kopia-Server {host} erreicht seinen S3-Bucket {bucket} wieder. Sicherungen können wieder laufen."),
        "never": "nie",
    },
    "es": {
        "test": ("Correo de prueba de Kopia desde {host}",
                 "Este correo de prueba viene del servidor de copias Kopia {host}.\nLas alertas le llegarán de la misma forma."),
        "owner_late": ("Copia atrasada: {machine}",
                       "El equipo {machine} no ha completado una copia en {host} desde hace {hours} horas.\n"
                       "Última copia: {last}.\n\nEncienda el equipo, conéctelo a la red y deje Kopia en marcha."),
        "admin_late": ("Copia atrasada: {machine} ({hours} h)",
                       "El equipo {machine} no ha completado una copia en {host} desde hace {hours} horas.\n"
                       "Última copia: {last}.\nPropietario: {owner}."),
        "back_ok": ("Copia de nuevo normal: {machine}",
                    "El equipo {machine} ha completado de nuevo una copia en {host} el {last}."),
        "snapshot_errors": ("Copia con errores: {machine}",
                            "La última copia de {machine} en {host} el {last} no pudo leer algunos archivos o carpetas. Número de errores: {count}.\n"
                            "Parte de los datos falta en esta copia. Propietario: {owner}.\n\n"
                            "La lista de archivos con error está en las carpetas del equipo, en la página Clientes."),
        "errors_cleared": ("Ya no hay errores de copia: {machine}",
                           "Ninguna carpeta de {machine} en {host} tiene ya errores de copia."),
        "verify_failed": ("Fallo en la verificación de copias en {host}",
                          "La comprobación periódica del repositorio de copias de {host} encontró errores:\n\n{details}"),
        "storage_unreachable": ("Almacenamiento S3 inaccesible en {host}",
                                "El servidor Kopia {host} no puede acceder a su bucket S3 {bucket} en {endpoint}. Las copias fallan hasta que vuelva a responder.\nRevise el servicio S3, las claves y la red."),
        "storage_back": ("Almacenamiento S3 accesible de nuevo en {host}",
                         "El servidor Kopia {host} vuelve a acceder a su bucket S3 {bucket}. Las copias pueden continuar."),
        "never": "nunca",
    },
    "pt": {
        "test": ("Mensagem de teste do Kopia em {host}",
                 "Esta mensagem de teste vem do servidor de cópias Kopia {host}.\nOs alertas chegarão da mesma forma."),
        "owner_late": ("Cópia em atraso: {machine}",
                       "A máquina {machine} não concluiu uma cópia para {host} há {hours} horas.\n"
                       "Última cópia: {last}.\n\nLigue a máquina, ligue-a à rede e deixe o Kopia a correr."),
        "admin_late": ("Cópia em atraso: {machine} ({hours} h)",
                       "A máquina {machine} não concluiu uma cópia para {host} há {hours} horas.\n"
                       "Última cópia: {last}.\nProprietário: {owner}."),
        "back_ok": ("Cópia de novo normal: {machine}",
                    "A máquina {machine} concluiu de novo uma cópia para {host} em {last}."),
        "snapshot_errors": ("Cópia com erros: {machine}",
                            "A última cópia de {machine} para {host} em {last} não conseguiu ler alguns ficheiros ou pastas. Número de erros: {count}.\n"
                            "Parte dos dados falta nesta cópia. Proprietário: {owner}.\n\n"
                            "A lista dos ficheiros com erro está nas pastas da máquina, na página Clientes."),
        "errors_cleared": ("Já não há erros de cópia: {machine}",
                           "Nenhuma pasta de {machine} em {host} tem já erros de cópia."),
        "verify_failed": ("Falha na verificação das cópias em {host}",
                          "A verificação periódica do repositório de cópias de {host} encontrou erros:\n\n{details}"),
        "storage_unreachable": ("Armazenamento S3 inacessível em {host}",
                                "O servidor Kopia {host} não consegue aceder ao seu bucket S3 {bucket} em {endpoint}. As cópias falham até que volte a responder.\nVerifique o serviço S3, as chaves e a rede."),
        "storage_back": ("Armazenamento S3 novamente acessível em {host}",
                         "O servidor Kopia {host} volta a aceder ao seu bucket S3 {bucket}. As cópias podem continuar."),
        "never": "nunca",
    },
    "pt_BR": {
        "test": ("E-mail de teste do Kopia em {host}",
                 "Este e-mail de teste vem do servidor de backup Kopia {host}.\nOs alertas chegarão do mesmo jeito."),
        "owner_late": ("Backup atrasado: {machine}",
                       "A máquina {machine} não concluiu um backup em {host} há {hours} horas.\n"
                       "Último backup: {last}.\n\nLigue a máquina, conecte-a à rede e deixe o Kopia rodando."),
        "admin_late": ("Backup atrasado: {machine} ({hours} h)",
                       "A máquina {machine} não concluiu um backup em {host} há {hours} horas.\n"
                       "Último backup: {last}.\nProprietário: {owner}."),
        "back_ok": ("Backup normalizado: {machine}",
                    "A máquina {machine} concluiu de novo um backup em {host} em {last}."),
        "snapshot_errors": ("Backup com erros: {machine}",
                            "O último backup de {machine} em {host} em {last} não conseguiu ler alguns arquivos ou pastas. Número de erros: {count}.\n"
                            "Parte dos dados está faltando neste backup. Proprietário: {owner}.\n\n"
                            "A lista dos arquivos com erro está nas pastas da máquina, na página Clientes."),
        "errors_cleared": ("Não há mais erros de backup: {machine}",
                           "Nenhuma pasta de {machine} em {host} tem mais erros de backup."),
        "verify_failed": ("Falha na verificação dos backups em {host}",
                          "A verificação periódica do repositório de backup de {host} encontrou erros:\n\n{details}"),
        "storage_unreachable": ("Armazenamento S3 inacessível em {host}",
                                "O servidor Kopia {host} não consegue acessar seu bucket S3 {bucket} em {endpoint}. Os backups falham até que ele volte a responder.\nVerifique o serviço S3, as chaves e a rede."),
        "storage_back": ("Armazenamento S3 acessível novamente em {host}",
                         "O servidor Kopia {host} voltou a acessar seu bucket S3 {bucket}. Os backups podem continuar."),
        "never": "nunca",
    },
    "eu": {
        "test": ("Kopia proba-mezua {host} zerbitzaritik",
                 "Proba-mezu hau {host} Kopia babeskopia-zerbitzaritik dator.\nAlertak modu berean iritsiko zaizkizu."),
        "owner_late": ("Babeskopia atzeratuta: {machine}",
                       "{machine} makinak ez du babeskopiarik amaitu {host} zerbitzarian azken {hours} orduetan.\n"
                       "Azken babeskopia: {last}.\n\nPiztu makina, konektatu sarera eta utzi Kopia martxan."),
        "admin_late": ("Babeskopia atzeratuta: {machine} ({hours} h)",
                       "{machine} makinak ez du babeskopiarik amaitu {host} zerbitzarian azken {hours} orduetan.\n"
                       "Azken babeskopia: {last}.\nJabea: {owner}."),
        "back_ok": ("Babeskopia normaltasunera itzuli da: {machine}",
                    "{machine} makinak berriro babeskopia bat amaitu du {host} zerbitzarian: {last}."),
        "snapshot_errors": ("Babeskopia erroreekin: {machine}",
                            "{machine} makinaren azken babeskopiak ({host}, {last}) ezin izan ditu fitxategi edo karpeta batzuk irakurri. Errore kopurua: {count}.\n"
                            "Datuen zati bat falta da babeskopia honetan. Jabea: {owner}.\n\n"
                            "Errorea duten fitxategien zerrenda makinaren karpetetan dago, Bezeroak orrian."),
        "errors_cleared": ("Ez dago babeskopia-errorerik: {machine}",
                           "{machine} makinaren karpeta batek ere ez du babeskopia-errorerik {host} zerbitzarian."),
        "verify_failed": ("Babeskopien egiaztapenak huts egin du {host} zerbitzarian",
                          "{host} zerbitzariko babeskopia-biltegiaren aldizkako egiaztapenak erroreak aurkitu ditu:\n\n{details}"),
        "storage_unreachable": ("S3 biltegia ezin da atzitu {host} zerbitzarian",
                                "{host} Kopia zerbitzariak ezin du {endpoint} helbideko {bucket} S3 bucketa atzitu. Babeskopiek huts egingo dute berriro erantzun arte.\nEgiaztatu S3 zerbitzua, gakoak eta sarea."),
        "storage_back": ("S3 biltegia berriro atzigarri {host} zerbitzarian",
                         "{host} Kopia zerbitzariak berriro atzitzen du {bucket} S3 bucketa. Babeskopiek jarraitu dezakete."),
        "never": "inoiz ez",
    },
}


def word(key, lang):
    return TEMPLATES.get(lang, TEMPLATES["en"]).get(key) or TEMPLATES["en"][key]


def render(kind, lang, **values):
    subject, body = TEMPLATES.get(lang, TEMPLATES["en"]).get(kind) or TEMPLATES["en"][kind]
    return subject.format(**values), body.format(**values)
