# HumanNode Teams per gli integratori

Il gestionale legge le etichette e passa al gruppo privato solo quelle incerte. Il pilota usa dati sintetici. Il server verifica le firme degli operatori. Non sono previsti pagamenti.

1. [Installa Python o JavaScript](../README.md#install-from-github) e apri il [portale sviluppatori](https://human-node.cloud/teams/developers/).
2. Dalla [dashboard](https://teams.human-node.cloud/dashboard/teams/) genera una chiave per le richieste del gruppo di prova. Configura sul server HN_TEAMS_KEY e HN_TEAMS_GROUP.
3. Esegui un esempio [Python](../python/README.md) oppure [Node.js](../javascript/README.md). Usa first_valid per la prima risposta utile o majority per attendere tre operatori e richiedere almeno due risposte concordi.
4. Salva l’identificativo della pratica prima dell’invio. In caso di timeout ripeti la stessa richiesta con lo stesso identificativo e contenuto. Conserva il valore work.
5. Dopo il webhook, oppure dopo almeno cinque secondi, leggi lo stato con la stessa politica. Usa la risposta solo con DELIVERED e validala prima di inserirla nel gestionale. Con UNREADABLE acquisisci un’immagine migliore. Con REVIEW_REQUIRED coinvolgi il supervisore. Fermati con EXPIRED o REVOKED.

Per gli agenti segui la [guida MCP](mcp.md). Conserva le chiavi sul server e usa un catalogo privato distinto per ogni gruppo.
