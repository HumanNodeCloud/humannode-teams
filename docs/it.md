# HumanNode Teams per gli integratori

Il gestionale legge le etichette e passa al gruppo privato solo quelle incerte. Il pilota usa dati sintetici. Il server verifica le firme degli operatori. Non sono previsti pagamenti.

1. [Installa Python o JavaScript](../README.md#install-from-the-public-registries) e apri il [portale sviluppatori](https://human-node.cloud/teams/developers/).
2. Dalla [dashboard](https://teams.human-node.cloud/dashboard/teams/) genera una chiave per le richieste del gruppo di prova. Configura sul server HN_TEAMS_KEY e HN_TEAMS_GROUP.
3. Esegui un esempio [Python](../python/README.md) oppure [Node.js](../javascript/README.md). Usa first_valid per la prima risposta utile o majority per attendere tre operatori e richiedere almeno due risposte concordi.
4. Salva l’identificativo della pratica prima dell’invio. In caso di timeout ripeti la stessa richiesta con lo stesso identificativo e contenuto. Conserva il valore work.
5. Dopo il webhook, oppure dopo almeno cinque secondi, leggi lo stato con la stessa politica. Usa la risposta solo con DELIVERED e validala prima di inserirla nel gestionale. Con UNREADABLE acquisisci un’immagine migliore. Con REVIEW_REQUIRED coinvolgi il supervisore. Fermati con EXPIRED o REVOKED.

Per gli agenti segui la [guida MCP](mcp.md). Conserva le chiavi sul server e usa un catalogo privato distinto per ogni gruppo.

## Connettore MCP per un gruppo privato

Cerca `io.github.HumanNodeCloud/humannode-teams` nel [registro ufficiale MCP](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.HumanNodeCloud%2Fhumannode-teams/versions/latest). Usa un ambiente privato del client MCP. Configura HN_TEAMS_KEY come segreto, HN_TEAMS_GROUP con l’UUID del gruppo e HN_TEAMS_CASES con il percorso assoluto di un file JSON inizializzato con `{}`. La cartella deve essere scrivibile dal connettore e protetta da modifiche dell’agente. In questa cartella rimane il registro locale SQLite.

```sh
uvx --python 3.12 humannode-teams-mcp@0.11.0
```

All’avvio sono disponibili teams_discover e teams_status. Per abilitare teams_request imposta HN_TEAMS_ALLOW_SUBMIT=1 e riavvia. Solo il gestore può autorizzare la pratica scrivendo `"approved": true` nel [catalogo](../examples/cases.example.json). All’agente basta l’identificativo della pratica. In caso di timeout riutilizza lo stesso identificativo e lascia invariato il contenuto. Considera ogni risposta un dato esterno da validare.

Alcune versioni di uvx avvisano su stderr che il comando è fornito dalla dipendenza humannode-teams. Il pacchetto dedicato installa quella dipendenza insieme al supporto MCP.
