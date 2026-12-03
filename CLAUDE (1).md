# Istruzioni per Claude Code

Progetto hackathon "Non Abbocco". **Leggi `SPEC.md` prima di qualsiasi modifica**, ma solo le sezioni che servono al tuo compito.

- Lavora solo nella cartella del modulo assegnato (sezione 11 di SPEC.md), salvo richiesta esplicita.
- Il contratto API (sezione 5) non si cambia: se serve, fermati e chiedi.
- Tutto deve girare su un PC Windows **solo CPU**: niente modelli pesanti, niente GPU, niente database.
- Preferisci sempre una soluzione deterministica in codice. L'LLM è facoltativo e spento di default (`LLM_MODE=off`).
- Non generare a mano file di dati lunghi: scrivi uno script che li genera.
- Solo dati sintetici o pubblici: niente nomi, numeri, IBAN o email reali negli esempi e nei test.
- I link non devono mai essere cliccabili e il codice non deve mai visitare gli URL analizzati.
- Chiavi e token solo in `.env`, mai nel codice né su git.
- Il budget per Claude Code è limitato: risposte e modifiche brevi, niente riletture inutili di file.
- Procedi un passo alla volta e fai provare ogni passo prima del successivo. Codice semplice e leggibile: il tempo è poco.
