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
                       "Some backups of the machine {machine} to {host} are late.\n\n"
                       "Late folders:\n{folders}\n\nPlease switch the machine on, connect it to the network and leave Kopia running."),
        "admin_late": ("Backup late: {machine}",
                       "Some backups of the machine {machine} to {host} are late.\n"
                       "Owner: {owner}.\n\nLate folders:\n{folders}"),
        "back_ok": ("Backup back to normal: {machine}",
                    "The machine {machine} has no late folder on {host} anymore.\nLast backup: {last}."),
        "snapshot_errors": ("Backup with errors: {machine}",
                            "The last backup of {machine} to {host} at {last} could not read some files or folders. Number of errors: {count}.\n"
                            "Part of the data is missing from this backup. Owner: {owner}.\n\n"
                            "The list of files in error is in the folders of the machine, on the Machines page."),
        "errors_cleared": ("No backup errors anymore: {machine}",
                           "No folder of {machine} on {host} has backup errors anymore."),
        "verify_failed": ("Backup verification failed on {host}",
                          "The periodic check of the backup repository of {host} found errors:\n\n{details}"),
        "storage_unreachable": ("S3 storage unreachable on {host}",
                                "The Kopia server {host} cannot reach its S3 bucket {bucket} on {endpoint}. Backups fail until it answers again.\nCheck the S3 service, the keys and the network."),
        "storage_back": ("S3 storage back on {host}",
                         "The Kopia server {host} reaches its S3 bucket {bucket} again. Backups can run."),
        "server_down": ("Kopia server down on {host}",
                        "The Kopia server {host} does not answer. Backups fail until it runs again.\nCheck the Status page of the module, then the logs of the instance. If the server was stopped on purpose, no action is needed."),
        "server_back": ("Kopia server back on {host}",
                        "The Kopia server {host} answers again. Backups can run."),
        "disk_full": ("Backup disk almost full on {host}",
                      "The disk that holds the backups of {host} is {percent}% full. When it is full, the machines cannot back up any more.\n"
                      "Free some space outside the kopia-repository volume, or move the repository to a bigger additional disk. The admin guide explains the move under \"Clone and move\". Never delete the other files of that volume by hand: they are the backups.\n"
                      "A lower retention on the Policies page also helps, but the space comes back only after a few days.\n"
                      "Only if the disk is already full, delete the file RESERVED-SPACE-delete-if-disk-full at the top of the kopia-repository volume. It gives 1 GB for a short time: free more space at once, the machines fill it again."),
        "disk_back": ("Backup disk back to normal on {host}",
                      "The disk that holds the backups of {host} is {percent}% full, under the alert level."),
        "cache_full": ("Cache disk almost full on {host}",
                       "The disk of the node that holds the local cache of {host} is {percent}% full. The backups are in the S3 bucket, but they can fail when this disk is full.\n"
                       "Free some space on this disk, or lower the cache size on the Settings page."),
        "cache_back": ("Cache disk back to normal on {host}",
                       "The disk of the node that holds the local cache of {host} is {percent}% full, under the alert level."),
        "never": "never",
        "folder_line": "- {path}\n  Last backup: {last}",
        "clock_ahead": "  One backup is dated in the future and does not count. Check the clock of the machine.",
        "whole_machine": "The whole machine",
        "more_folders": "Other late folders: {count}",
    },
    "fr": {
        "test": ("Mail de test Kopia depuis {host}",
                 "Ce mail de test vient du serveur de sauvegarde Kopia {host}.\nLes alertes vous parviendront de la même façon."),
        "owner_late": ("Sauvegarde en retard : {machine}",
                       "Certaines sauvegardes de la machine {machine} vers {host} sont en retard.\n\n"
                       "Dossiers en retard :\n{folders}\n\nAllumez la machine, connectez-la au réseau et laissez Kopia tourner."),
        "admin_late": ("Sauvegarde en retard : {machine}",
                       "Certaines sauvegardes de la machine {machine} vers {host} sont en retard.\n"
                       "Propriétaire : {owner}.\n\nDossiers en retard :\n{folders}"),
        "back_ok": ("Sauvegarde revenue à la normale : {machine}",
                    "Plus aucun dossier de la machine {machine} n'est en retard sur {host}.\nDernière sauvegarde : {last}."),
        "snapshot_errors": ("Sauvegarde avec erreurs : {machine}",
                            "La dernière sauvegarde de {machine} vers {host} le {last} n'a pas pu lire certains fichiers ou dossiers. Nombre d'erreurs : {count}.\n"
                            "Une partie des données manque dans cette sauvegarde. Propriétaire : {owner}.\n\n"
                            "La liste des fichiers en erreur se trouve dans les dossiers de la machine, page Machines."),
        "errors_cleared": ("Plus d'erreur de sauvegarde : {machine}",
                           "Plus aucun dossier de {machine} sur {host} n'a d'erreur de sauvegarde."),
        "verify_failed": ("Échec de la vérification des sauvegardes sur {host}",
                          "La vérification périodique du dépôt de sauvegarde de {host} a trouvé des erreurs :\n\n{details}"),
        "storage_unreachable": ("Stockage S3 injoignable sur {host}",
                                "Le serveur Kopia {host} n'arrive pas à joindre son bucket S3 {bucket} sur {endpoint}. Les sauvegardes échouent tant qu'il ne répond pas.\nVérifiez le service S3, les clés et le réseau."),
        "storage_back": ("Stockage S3 de nouveau joignable sur {host}",
                         "Le serveur Kopia {host} joint de nouveau son bucket S3 {bucket}. Les sauvegardes peuvent reprendre."),
        "server_down": ("Serveur Kopia arrêté sur {host}",
                        "Le serveur Kopia {host} ne répond plus. Aucune sauvegarde ne peut aboutir avant son redémarrage.\nConsultez la page Statut du module, puis les journaux de l'instance. Si l'arrêt était volontaire, il n'y a rien à faire."),
        "server_back": ("Serveur Kopia de retour sur {host}",
                        "Le serveur Kopia {host} répond à nouveau. Les sauvegardes peuvent reprendre."),
        "disk_full": ("Disque des sauvegardes presque plein sur {host}",
                      "Le disque qui contient les sauvegardes de {host} est plein à {percent} %. Une fois plein, les machines ne peuvent plus sauvegarder.\n"
                      "Libérez de la place en dehors du volume kopia-repository, ou déplacez le dépôt vers un disque supplémentaire plus grand. Le guide d'administration décrit le déplacement dans la section \"Clone and move\". Ne supprimez jamais à la main les autres fichiers de ce volume : ce sont les sauvegardes.\n"
                      "Réduire la rétention sur la page Politiques aide aussi, mais la place ne revient qu'au bout de quelques jours.\n"
                      "Seulement si le disque est déjà plein, supprimez le fichier RESERVED-SPACE-delete-if-disk-full à la racine du volume kopia-repository. Il libère 1 Go pour peu de temps : libérez tout de suite plus de place, car les machines le remplissent à nouveau."),
        "disk_back": ("Disque des sauvegardes revenu à la normale sur {host}",
                      "Le disque qui contient les sauvegardes de {host} est plein à {percent} %, sous le seuil d'alerte."),
        "cache_full": ("Disque du cache presque plein sur {host}",
                       "Le disque du nœud qui contient le cache local de {host} est plein à {percent} %. Les sauvegardes sont dans le bucket S3, mais elles peuvent échouer quand ce disque est plein.\n"
                       "Libérez de la place sur ce disque, ou réduisez la taille du cache sur la page Paramètres."),
        "cache_back": ("Disque du cache revenu à la normale sur {host}",
                       "Le disque du nœud qui contient le cache local de {host} est plein à {percent} %, sous le seuil d'alerte."),
        "never": "jamais",
        "folder_line": "- {path}\n  Dernière sauvegarde : {last}",
        "clock_ahead": "  Une sauvegarde porte une date future et n'est pas prise en compte. Vérifiez l'horloge de la machine.",
        "whole_machine": "Toute la machine",
        "more_folders": "Autres dossiers en retard : {count}",
    },
    "it": {
        "test": ("Mail di prova Kopia da {host}",
                 "Questa mail di prova arriva dal server di backup Kopia {host}.\nGli avvisi ti arriveranno allo stesso modo."),
        "owner_late": ("Backup in ritardo: {machine}",
                       "Alcuni backup della macchina {machine} verso {host} sono in ritardo.\n\n"
                       "Cartelle in ritardo:\n{folders}\n\nAccendi la macchina, collegala alla rete e lascia Kopia in esecuzione."),
        "admin_late": ("Backup in ritardo: {machine}",
                       "Alcuni backup della macchina {machine} verso {host} sono in ritardo.\n"
                       "Proprietario: {owner}.\n\nCartelle in ritardo:\n{folders}"),
        "back_ok": ("Backup tornato normale: {machine}",
                    "La macchina {machine} non ha più cartelle in ritardo su {host}.\nUltimo backup: {last}."),
        "snapshot_errors": ("Backup con errori: {machine}",
                            "L'ultimo backup di {machine} verso {host} il {last} non ha potuto leggere alcuni file o cartelle. Numero di errori: {count}.\n"
                            "Una parte dei dati manca in questo backup. Proprietario: {owner}.\n\n"
                            "L'elenco dei file in errore si trova nelle cartelle della macchina, pagina Macchine."),
        "errors_cleared": ("Nessun errore di backup: {machine}",
                           "Nessuna cartella di {machine} su {host} ha più errori di backup."),
        "verify_failed": ("Verifica dei backup fallita su {host}",
                          "Il controllo periodico del repository di backup di {host} ha trovato errori:\n\n{details}"),
        "storage_unreachable": ("Storage S3 non raggiungibile su {host}",
                                "Il server Kopia {host} non riesce a raggiungere il bucket S3 {bucket} su {endpoint}. I backup falliscono finché non risponde.\nControlla il servizio S3, le chiavi e la rete."),
        "storage_back": ("Storage S3 di nuovo raggiungibile su {host}",
                         "Il server Kopia {host} raggiunge di nuovo il bucket S3 {bucket}. I backup possono riprendere."),
        "server_down": ("Server Kopia fermo su {host}",
                        "Il server Kopia {host} non risponde. I backup non riescono finché non torna attivo.\nGuarda la pagina Stato del modulo, poi i log dell'istanza. Se il server è stato fermato apposta, non serve fare nulla."),
        "server_back": ("Server Kopia di nuovo attivo su {host}",
                        "Il server Kopia {host} risponde di nuovo. I backup possono ripartire."),
        "disk_full": ("Disco dei backup quasi pieno su {host}",
                      "Il disco che contiene i backup di {host} è pieno al {percent}%. Quando sarà pieno, le macchine non potranno più fare backup.\n"
                      "Libera spazio fuori dal volume kopia-repository, oppure sposta il repository su un disco aggiuntivo più grande. La guida per l'amministratore spiega lo spostamento nella sezione \"Clone and move\". Non cancellare mai a mano gli altri file di quel volume: sono i backup.\n"
                      "Anche ridurre la conservazione nella pagina Criteri aiuta, ma lo spazio torna libero solo dopo qualche giorno.\n"
                      "Solo se il disco è già pieno, cancella il file RESERVED-SPACE-delete-if-disk-full nella cartella principale del volume kopia-repository. Libera 1 GB per poco tempo: libera subito altro spazio, perché le macchine lo riempiono di nuovo."),
        "disk_back": ("Disco dei backup tornato normale su {host}",
                      "Il disco che contiene i backup di {host} è pieno al {percent}%, sotto la soglia di avviso."),
        "cache_full": ("Disco della cache quasi pieno su {host}",
                       "Il disco del nodo che contiene la cache locale di {host} è pieno al {percent}%. I backup sono nel bucket S3, ma possono fallire quando questo disco è pieno.\n"
                       "Libera spazio su questo disco, oppure riduci la dimensione della cache nella pagina Impostazioni."),
        "cache_back": ("Disco della cache tornato normale su {host}",
                       "Il disco del nodo che contiene la cache locale di {host} è pieno al {percent}%, sotto la soglia di avviso."),
        "never": "mai",
        "folder_line": "- {path}\n  Ultimo backup: {last}",
        "clock_ahead": "  Un backup ha una data nel futuro e non viene considerato. Controlla l'orologio della macchina.",
        "whole_machine": "Tutta la macchina",
        "more_folders": "Altre cartelle in ritardo: {count}",
    },
    "de": {
        "test": ("Kopia-Testmail von {host}",
                 "Diese Testmail kommt vom Kopia-Backupserver {host}.\nWarnungen erreichen Sie auf dem gleichen Weg."),
        "owner_late": ("Sicherung überfällig: {machine}",
                       "Einige Sicherungen des Rechners {machine} auf {host} sind überfällig.\n\n"
                       "Überfällige Ordner:\n{folders}\n\nBitte schalten Sie den Rechner ein, verbinden Sie ihn mit dem Netz und lassen Sie Kopia laufen."),
        "admin_late": ("Sicherung überfällig: {machine}",
                       "Einige Sicherungen des Rechners {machine} auf {host} sind überfällig.\n"
                       "Besitzer: {owner}.\n\nÜberfällige Ordner:\n{folders}"),
        "back_ok": ("Sicherung wieder normal: {machine}",
                    "Der Rechner {machine} hat auf {host} keinen überfälligen Ordner mehr.\nLetzte Sicherung: {last}."),
        "snapshot_errors": ("Sicherung mit Fehlern: {machine}",
                            "Die letzte Sicherung von {machine} auf {host} am {last} konnte einige Dateien oder Ordner nicht lesen. Anzahl der Fehler: {count}.\n"
                            "Ein Teil der Daten fehlt in dieser Sicherung. Besitzer: {owner}.\n\n"
                            "Die Liste der fehlerhaften Dateien steht in den Ordnern des Rechners auf der Seite Rechner."),
        "errors_cleared": ("Keine Sicherungsfehler mehr: {machine}",
                           "Kein Ordner von {machine} auf {host} hat mehr Sicherungsfehler."),
        "verify_failed": ("Prüfung der Sicherungen fehlgeschlagen auf {host}",
                          "Die regelmäßige Prüfung des Sicherungs-Repositorys von {host} hat Fehler gefunden:\n\n{details}"),
        "storage_unreachable": ("S3-Speicher nicht erreichbar auf {host}",
                                "Der Kopia-Server {host} erreicht seinen S3-Bucket {bucket} auf {endpoint} nicht. Sicherungen schlagen fehl, bis er wieder antwortet.\nPrüfen Sie den S3-Dienst, die Schlüssel und das Netzwerk."),
        "storage_back": ("S3-Speicher wieder erreichbar auf {host}",
                         "Der Kopia-Server {host} erreicht seinen S3-Bucket {bucket} wieder. Sicherungen können wieder laufen."),
        "server_down": ("Kopia-Server ausgefallen auf {host}",
                        "Der Kopia-Server {host} antwortet nicht. Bis er wieder läuft, schlagen alle Sicherungen fehl.\nSehen Sie zuerst auf der Statusseite des Moduls nach, dann in den Protokollen der Instanz. Wurde der Server absichtlich angehalten, ist nichts zu tun."),
        "server_back": ("Kopia-Server wieder da auf {host}",
                        "Der Kopia-Server {host} antwortet wieder. Sicherungen sind wieder möglich."),
        "disk_full": ("Sicherungs-Festplatte fast voll auf {host}",
                      "Die Festplatte mit den Sicherungen von {host} ist zu {percent} % belegt. Ist sie voll, können die Rechner nicht mehr sichern.\n"
                      "Schaffen Sie Platz außerhalb des Volumes kopia-repository oder verschieben Sie das Repository auf eine größere zusätzliche Festplatte. Das Admin-Handbuch beschreibt das Verschieben im Abschnitt \"Clone and move\". Löschen Sie nie von Hand die anderen Dateien dieses Volumes: Das sind die Sicherungen.\n"
                      "Eine kürzere Aufbewahrung auf der Seite Richtlinien hilft auch, aber der Platz wird erst nach einigen Tagen frei.\n"
                      "Nur wenn die Festplatte schon voll ist, löschen Sie die Datei RESERVED-SPACE-delete-if-disk-full im obersten Ordner des Volumes kopia-repository. Sie gibt kurzzeitig 1 GB frei: Schaffen Sie sofort mehr Platz, denn die Rechner füllen ihn wieder."),
        "disk_back": ("Sicherungs-Festplatte wieder normal auf {host}",
                      "Die Festplatte mit den Sicherungen von {host} ist zu {percent} % belegt und liegt wieder unter der Warnschwelle."),
        "cache_full": ("Cache-Festplatte fast voll auf {host}",
                       "Die Festplatte des Knotens mit dem lokalen Cache von {host} ist zu {percent} % belegt. Die Sicherungen liegen im S3-Bucket, können aber fehlschlagen, wenn diese Festplatte voll ist.\n"
                       "Geben Sie auf dieser Festplatte Platz frei oder verkleinern Sie den Cache auf der Seite Einstellungen."),
        "cache_back": ("Cache-Festplatte wieder normal auf {host}",
                       "Die Festplatte des Knotens mit dem lokalen Cache von {host} ist zu {percent} % belegt und liegt wieder unter der Warnschwelle."),
        "never": "nie",
        "folder_line": "- {path}\n  Letzte Sicherung: {last}",
        "clock_ahead": "  Eine Sicherung trägt ein Datum in der Zukunft und zählt nicht. Prüfen Sie die Uhr des Rechners.",
        "whole_machine": "Der ganze Rechner",
        "more_folders": "Weitere überfällige Ordner: {count}",
    },
    "es": {
        "test": ("Correo de prueba de Kopia desde {host}",
                 "Este correo de prueba viene del servidor de copias Kopia {host}.\nLas alertas le llegarán de la misma forma."),
        "owner_late": ("Copia atrasada: {machine}",
                       "Algunas copias del equipo {machine} en {host} están atrasadas.\n\n"
                       "Carpetas atrasadas:\n{folders}\n\nEncienda el equipo, conéctelo a la red y deje Kopia en marcha."),
        "admin_late": ("Copia atrasada: {machine}",
                       "Algunas copias del equipo {machine} en {host} están atrasadas.\n"
                       "Propietario: {owner}.\n\nCarpetas atrasadas:\n{folders}"),
        "back_ok": ("Copia de nuevo normal: {machine}",
                    "El equipo {machine} ya no tiene carpetas atrasadas en {host}.\nÚltima copia: {last}."),
        "snapshot_errors": ("Copia con errores: {machine}",
                            "La última copia de {machine} en {host} el {last} no pudo leer algunos archivos o carpetas. Número de errores: {count}.\n"
                            "Parte de los datos falta en esta copia. Propietario: {owner}.\n\n"
                            "La lista de archivos con error está en las carpetas del equipo, en la página Equipos."),
        "errors_cleared": ("Ya no hay errores de copia: {machine}",
                           "Ninguna carpeta de {machine} en {host} tiene ya errores de copia."),
        "verify_failed": ("Fallo en la verificación de copias en {host}",
                          "La comprobación periódica del repositorio de copias de {host} encontró errores:\n\n{details}"),
        "storage_unreachable": ("Almacenamiento S3 inaccesible en {host}",
                                "El servidor Kopia {host} no puede acceder a su bucket S3 {bucket} en {endpoint}. Las copias fallan hasta que vuelva a responder.\nRevise el servicio S3, las claves y la red."),
        "storage_back": ("Almacenamiento S3 accesible de nuevo en {host}",
                         "El servidor Kopia {host} vuelve a acceder a su bucket S3 {bucket}. Las copias pueden continuar."),
        "server_down": ("Servidor Kopia caído en {host}",
                        "El servidor Kopia {host} no responde. Ninguna copia puede completarse hasta que vuelva a funcionar.\nRevise la página Estado del módulo y después los registros de la instancia. Si se detuvo a propósito, no hace falta hacer nada."),
        "server_back": ("Servidor Kopia de nuevo activo en {host}",
                        "El servidor Kopia {host} vuelve a responder. Las copias pueden hacerse otra vez."),
        "disk_full": ("Disco de copias casi lleno en {host}",
                      "El disco que guarda las copias de {host} está al {percent} %. Cuando se llene, los equipos ya no podrán hacer copias.\n"
                      "Libere espacio fuera del volumen kopia-repository o mueva el repositorio a un disco adicional más grande. La guía de administración explica el traslado en la sección \"Clone and move\". Nunca borre a mano los demás archivos de ese volumen: son las copias.\n"
                      "Reducir la retención en la página Políticas también ayuda, pero el espacio solo vuelve al cabo de unos días.\n"
                      "Solo si el disco ya está lleno, borre el archivo RESERVED-SPACE-delete-if-disk-full en la raíz del volumen kopia-repository. Da 1 GB durante poco tiempo: libere más espacio enseguida, porque los equipos lo vuelven a llenar."),
        "disk_back": ("Disco de copias de nuevo normal en {host}",
                      "El disco que guarda las copias de {host} está al {percent} %, por debajo del nivel de alerta."),
        "cache_full": ("Disco de la caché casi lleno en {host}",
                       "El disco del nodo que guarda la caché local de {host} está al {percent} %. Las copias están en el bucket S3, pero pueden fallar cuando este disco se llene.\n"
                       "Libere espacio en este disco o reduzca el tamaño de la caché en la página Ajustes."),
        "cache_back": ("Disco de la caché de nuevo normal en {host}",
                       "El disco del nodo que guarda la caché local de {host} está al {percent} %, por debajo del nivel de alerta."),
        "never": "nunca",
        "folder_line": "- {path}\n  Última copia: {last}",
        "clock_ahead": "  Una copia tiene fecha futura y no se tiene en cuenta. Revise el reloj del equipo.",
        "whole_machine": "Todo el equipo",
        "more_folders": "Otras carpetas atrasadas: {count}",
    },
    "pt": {
        "test": ("Mensagem de teste do Kopia em {host}",
                 "Esta mensagem de teste vem do servidor de cópias Kopia {host}.\nOs alertas chegarão da mesma forma."),
        "owner_late": ("Cópia em atraso: {machine}",
                       "Algumas cópias da máquina {machine} para {host} estão em atraso.\n\n"
                       "Pastas em atraso:\n{folders}\n\nLigue a máquina, ligue-a à rede e deixe o Kopia a correr."),
        "admin_late": ("Cópia em atraso: {machine}",
                       "Algumas cópias da máquina {machine} para {host} estão em atraso.\n"
                       "Proprietário: {owner}.\n\nPastas em atraso:\n{folders}"),
        "back_ok": ("Cópia de novo normal: {machine}",
                    "A máquina {machine} já não tem pastas em atraso em {host}.\nÚltima cópia: {last}."),
        "snapshot_errors": ("Cópia com erros: {machine}",
                            "A última cópia de {machine} para {host} em {last} não conseguiu ler alguns ficheiros ou pastas. Número de erros: {count}.\n"
                            "Parte dos dados falta nesta cópia. Proprietário: {owner}.\n\n"
                            "A lista dos ficheiros com erro está nas pastas da máquina, na página Máquinas."),
        "errors_cleared": ("Já não há erros de cópia: {machine}",
                           "Nenhuma pasta de {machine} em {host} tem já erros de cópia."),
        "verify_failed": ("Falha na verificação das cópias em {host}",
                          "A verificação periódica do repositório de cópias de {host} encontrou erros:\n\n{details}"),
        "storage_unreachable": ("Armazenamento S3 inacessível em {host}",
                                "O servidor Kopia {host} não consegue aceder ao seu bucket S3 {bucket} em {endpoint}. As cópias falham até que volte a responder.\nVerifique o serviço S3, as chaves e a rede."),
        "storage_back": ("Armazenamento S3 novamente acessível em {host}",
                         "O servidor Kopia {host} volta a aceder ao seu bucket S3 {bucket}. As cópias podem continuar."),
        "server_down": ("Servidor Kopia parado em {host}",
                        "O servidor Kopia {host} não responde. Nenhuma cópia consegue terminar enquanto não voltar a funcionar.\nConsulte a página Estado do módulo e, depois, os registos da instância. Se o servidor foi parado de propósito, não é preciso fazer nada."),
        "server_back": ("Servidor Kopia de volta em {host}",
                        "O servidor Kopia {host} voltou a responder. As cópias podem ser feitas outra vez."),
        "disk_full": ("Disco das cópias quase cheio em {host}",
                      "O disco que guarda as cópias de {host} está a {percent} % da capacidade. Quando encher, as máquinas deixam de conseguir fazer cópias.\n"
                      "Liberte espaço fora do volume kopia-repository ou mova o repositório para um disco adicional maior. O guia de administração explica a mudança na secção \"Clone and move\". Nunca apague à mão os outros ficheiros desse volume: são as cópias.\n"
                      "Reduzir a retenção na página Políticas também ajuda, mas o espaço só volta ao fim de alguns dias.\n"
                      "Só se o disco já estiver cheio, apague o ficheiro RESERVED-SPACE-delete-if-disk-full na raiz do volume kopia-repository. Dá 1 GB por pouco tempo: liberte mais espaço logo a seguir, porque as máquinas voltam a enchê-lo."),
        "disk_back": ("Disco das cópias de novo normal em {host}",
                      "O disco que guarda as cópias de {host} está a {percent} % da capacidade, abaixo do nível de alerta."),
        "cache_full": ("Disco da cache quase cheio em {host}",
                       "O disco do nó que guarda a cache local de {host} está a {percent} % da capacidade. As cópias estão no bucket S3, mas podem falhar quando este disco encher.\n"
                       "Liberte espaço neste disco ou reduza o tamanho da cache na página Definições."),
        "cache_back": ("Disco da cache de novo normal em {host}",
                       "O disco do nó que guarda a cache local de {host} está a {percent} % da capacidade, abaixo do nível de alerta."),
        "never": "nunca",
        "folder_line": "- {path}\n  Última cópia: {last}",
        "clock_ahead": "  Uma cópia tem uma data no futuro e não é contada. Verifique o relógio da máquina.",
        "whole_machine": "A máquina inteira",
        "more_folders": "Outras pastas em atraso: {count}",
    },
    "pt_BR": {
        "test": ("E-mail de teste do Kopia em {host}",
                 "Este e-mail de teste vem do servidor de backup Kopia {host}.\nOs alertas chegarão do mesmo jeito."),
        "owner_late": ("Backup atrasado: {machine}",
                       "Alguns backups da máquina {machine} em {host} estão atrasados.\n\n"
                       "Pastas atrasadas:\n{folders}\n\nLigue a máquina, conecte-a à rede e deixe o Kopia rodando."),
        "admin_late": ("Backup atrasado: {machine}",
                       "Alguns backups da máquina {machine} em {host} estão atrasados.\n"
                       "Proprietário: {owner}.\n\nPastas atrasadas:\n{folders}"),
        "back_ok": ("Backup normalizado: {machine}",
                    "A máquina {machine} não tem mais pastas atrasadas em {host}.\nÚltimo backup: {last}."),
        "snapshot_errors": ("Backup com erros: {machine}",
                            "O último backup de {machine} em {host} em {last} não conseguiu ler alguns arquivos ou pastas. Número de erros: {count}.\n"
                            "Parte dos dados está faltando neste backup. Proprietário: {owner}.\n\n"
                            "A lista dos arquivos com erro está nas pastas da máquina, na página Máquinas."),
        "errors_cleared": ("Não há mais erros de backup: {machine}",
                           "Nenhuma pasta de {machine} em {host} tem mais erros de backup."),
        "verify_failed": ("Falha na verificação dos backups em {host}",
                          "A verificação periódica do repositório de backup de {host} encontrou erros:\n\n{details}"),
        "storage_unreachable": ("Armazenamento S3 inacessível em {host}",
                                "O servidor Kopia {host} não consegue acessar seu bucket S3 {bucket} em {endpoint}. Os backups falham até que ele volte a responder.\nVerifique o serviço S3, as chaves e a rede."),
        "storage_back": ("Armazenamento S3 acessível novamente em {host}",
                         "O servidor Kopia {host} voltou a acessar seu bucket S3 {bucket}. Os backups podem continuar."),
        "server_down": ("Servidor Kopia fora do ar em {host}",
                        "O servidor Kopia {host} não está respondendo. Os backups vão falhar até ele voltar a funcionar.\nVeja a página Status do módulo e depois os logs da instância. Se o servidor foi parado de propósito, não precisa fazer nada."),
        "server_back": ("Servidor Kopia no ar de novo em {host}",
                        "O servidor Kopia {host} voltou a responder. Os backups podem rodar de novo."),
        "disk_full": ("Disco de backup quase cheio em {host}",
                      "O disco que guarda os backups de {host} está com {percent}% de uso. Quando ele encher, as máquinas não vão mais conseguir fazer backup.\n"
                      "Libere espaço fora do volume kopia-repository ou mova o repositório para um disco adicional maior. O guia do administrador explica a mudança na seção \"Clone and move\". Nunca apague manualmente os outros arquivos desse volume: eles são os backups.\n"
                      "Reduzir a retenção na página Políticas também ajuda, mas o espaço só volta depois de alguns dias.\n"
                      "Só se o disco já estiver cheio, apague o arquivo RESERVED-SPACE-delete-if-disk-full na raiz do volume kopia-repository. Ele dá 1 GB por pouco tempo: libere mais espaço logo em seguida, porque as máquinas vão enchê-lo de novo."),
        "disk_back": ("Disco de backup normalizado em {host}",
                      "O disco que guarda os backups de {host} está com {percent}% de uso, abaixo do nível de alerta."),
        "cache_full": ("Disco do cache quase cheio em {host}",
                       "O disco do nó que guarda o cache local de {host} está com {percent}% de uso. Os backups ficam no bucket S3, mas podem falhar quando este disco encher.\n"
                       "Libere espaço neste disco ou reduza o tamanho do cache na página Configurações."),
        "cache_back": ("Disco do cache normalizado em {host}",
                       "O disco do nó que guarda o cache local de {host} está com {percent}% de uso, abaixo do nível de alerta."),
        "never": "nunca",
        "folder_line": "- {path}\n  Último backup: {last}",
        "clock_ahead": "  Um backup está com data no futuro e não é considerado. Confira o relógio da máquina.",
        "whole_machine": "A máquina toda",
        "more_folders": "Outras pastas atrasadas: {count}",
    },
    "eu": {
        "test": ("Kopia proba-mezua {host} zerbitzaritik",
                 "Proba-mezu hau {host} Kopia babeskopia-zerbitzaritik dator.\nAlertak modu berean iritsiko zaizkizu."),
        "owner_late": ("Babeskopia atzeratuta: {machine}",
                       "{machine} makinaren babeskopia batzuk atzeratuta daude {host} zerbitzarian.\n\n"
                       "Karpeta atzeratuak:\n{folders}\n\nPiztu makina, konektatu sarera eta utzi Kopia martxan."),
        "admin_late": ("Babeskopia atzeratuta: {machine}",
                       "{machine} makinaren babeskopia batzuk atzeratuta daude {host} zerbitzarian.\n"
                       "Jabea: {owner}.\n\nKarpeta atzeratuak:\n{folders}"),
        "back_ok": ("Babeskopia normaltasunera itzuli da: {machine}",
                    "{machine} makinak ez du karpeta atzeraturik {host} zerbitzarian.\nAzken babeskopia: {last}."),
        "snapshot_errors": ("Babeskopia erroreekin: {machine}",
                            "{machine} makinaren azken babeskopiak ({host}, {last}) ezin izan ditu fitxategi edo karpeta batzuk irakurri. Errore kopurua: {count}.\n"
                            "Datuen zati bat falta da babeskopia honetan. Jabea: {owner}.\n\n"
                            "Errorea duten fitxategien zerrenda makinaren karpetetan dago, Makinak orrian."),
        "errors_cleared": ("Ez dago babeskopia-errorerik: {machine}",
                           "{machine} makinaren karpeta batek ere ez du babeskopia-errorerik {host} zerbitzarian."),
        "verify_failed": ("Babeskopien egiaztapenak huts egin du {host} zerbitzarian",
                          "{host} zerbitzariko babeskopia-biltegiaren aldizkako egiaztapenak erroreak aurkitu ditu:\n\n{details}"),
        "storage_unreachable": ("S3 biltegia ezin da atzitu {host} zerbitzarian",
                                "{host} Kopia zerbitzariak ezin du {endpoint} helbideko {bucket} S3 bucketa atzitu. Babeskopiek huts egingo dute berriro erantzun arte.\nEgiaztatu S3 zerbitzua, gakoak eta sarea."),
        "storage_back": ("S3 biltegia berriro atzigarri {host} zerbitzarian",
                         "{host} Kopia zerbitzariak berriro atzitzen du {bucket} S3 bucketa. Babeskopiek jarraitu dezakete."),
        "server_down": ("Kopia zerbitzaria geldirik {host} zerbitzarian",
                        "{host} Kopia zerbitzariak ez du erantzuten. Berriro martxan jarri arte, babeskopia guztiek huts egingo dute.\nBegiratu moduluaren Egoera orria, eta gero instantziaren erregistroak. Zerbitzaria nahita gelditu bazen, ez dago ezer egin beharrik."),
        "server_back": ("Kopia zerbitzaria berriro martxan {host} zerbitzarian",
                        "{host} Kopia zerbitzariak berriro erantzuten du. Babeskopiak egin daitezke berriro."),
        "disk_full": ("Babeskopien diskoa ia beteta {host} zerbitzarian",
                      "{host} zerbitzariaren babeskopiak gordetzen dituen diskoa % {percent} beteta dago. Betetzen denean, makinek ezin izango dute babeskopiarik egin.\n"
                      "Egin tokia kopia-repository bolumenetik kanpo, edo eraman biltegia disko gehigarri handiago batera. Administratzailearen gidak \"Clone and move\" atalean azaltzen du nola eraman. Ez ezabatu inoiz eskuz bolumen horretako beste fitxategiak: babeskopiak dira.\n"
                      "Politikak orrian atxikipena murrizteak ere laguntzen du, baina tokia egun batzuk geroago baino ez da itzultzen.\n"
                      "Diskoa dagoeneko beteta badago soilik, ezabatu RESERVED-SPACE-delete-if-disk-full fitxategia kopia-repository bolumenaren erroan. 1 GB ematen du denbora laburrez: askatu leku gehiago berehala, makinek berriro beteko dute eta."),
        "disk_back": ("Babeskopien diskoa normaltasunera itzuli da {host} zerbitzarian",
                      "{host} zerbitzariaren babeskopiak gordetzen dituen diskoa % {percent} beteta dago, alerta-mailatik behera."),
        "cache_full": ("Cachearen diskoa ia beteta {host} zerbitzarian",
                       "{host} zerbitzariaren cache lokala gordetzen duen nodoaren diskoa % {percent} beteta dago. Babeskopiak S3 bucketean daude, baina huts egin dezakete disko hau betetzen denean.\n"
                       "Askatu lekua disko honetan, edo txikitu cachearen tamaina Ezarpenak orrian."),
        "cache_back": ("Cachearen diskoa normaltasunera itzuli da {host} zerbitzarian",
                       "{host} zerbitzariaren cache lokala gordetzen duen nodoaren diskoa % {percent} beteta dago, alerta-mailatik behera."),
        "never": "inoiz ez",
        "folder_line": "- {path}\n  Azken babeskopia: {last}",
        "clock_ahead": "  Babeskopia batek etorkizuneko data du eta ez da kontuan hartzen. Egiaztatu makinaren ordularia.",
        "whole_machine": "Makina osoa",
        "more_folders": "Beste karpeta atzeratu batzuk: {count}",
    },
}


# A longer list helps nobody: the Machines page has them all
MAX_FOLDERS = 10
MAX_NAME = 200


def safe_name(path):
    """A folder name comes from the machine: keep it on one line, and short."""
    return "".join(c if c.isprintable() else "?" for c in path[:MAX_NAME])


def folder_list(folders, lang):
    """Body lines for [{path, last, clock_ahead}], in the order given. An empty path is the whole machine."""
    lines = []
    for folder in folders[:MAX_FOLDERS]:
        name = safe_name(folder["path"]) if folder["path"] else word("whole_machine", lang)
        lines.append(word("folder_line", lang).format(path=name, last=folder["last"]))
        if folder["clock_ahead"]:
            lines.append(word("clock_ahead", lang))
    if len(folders) > MAX_FOLDERS:
        lines.append(word("more_folders", lang).format(count=len(folders) - MAX_FOLDERS))
    return "\n".join(lines)


def word(key, lang):
    return TEMPLATES.get(lang, TEMPLATES["en"]).get(key) or TEMPLATES["en"][key]


def render(kind, lang, **values):
    subject, body = TEMPLATES.get(lang, TEMPLATES["en"]).get(kind) or TEMPLATES["en"][kind]
    return subject.format(**values), body.format(**values)
