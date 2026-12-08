# STARK_OS — Hand Gesture Virtual Mouse

STARK_OS è un progetto Python che trasforma una webcam in un'interfaccia di controllo del mouse tramite gesti delle mani. Il rilevamento è affidato a **MediaPipe Hand Landmarker**, mentre il puntatore e le azioni del mouse vengono gestiti con **Pynput**.

L'applicazione mostra il flusso della webcam con la scheletrizzazione delle mani e una HUD laterale in stile J.A.R.V.I.S., con informazioni sul tracking e sullo stato dei comandi.

## Funzionalità

- Rilevamento simultaneo di due mani.
- Movimento del puntatore tramite la mano fisica destra.
- Click sinistro e trascinamento (*drag & drop*) tramite la mano fisica sinistra.
- Click destro e scorrimento tramite gesti distinti.
- Movimento del cursore con smoothing adattivo.
- Acquisizione dei fotogrammi in un thread separato.
- HUD con stato delle mani, FPS, stato del mouse e mappa della posizione del cursore.
- Disattivazione temporanea del controllo del mouse tramite tastiera.

## Gesti e controlli

| Mano | Gesto | Azione |
|---|---|---|
| Destra | Muovi la punta dell'indice | Sposta il puntatore |
| Sinistra | Unisci pollice e indice | Click sinistro; mantieni le dita unite per trascinare |
| Sinistra | Unisci pollice e medio | Click destro |
| Sinistra | Unisci pollice e anulare, poi muovi la mano verticalmente | Scorrimento della pagina |

I gesti di click e scroll vengono riconosciuti quando le dita indicate sono sufficientemente vicine. Per lo scroll, il polso viene usato come punto di ancoraggio iniziale.

**Tasti disponibili nella finestra dell'applicazione:**

- `M`: attiva o disattiva il controllo del mouse.
- `ESC` oppure `Q`: chiude l'applicazione.

> **Attenzione:** quando il controllo è attivo, i gesti generano eventi reali sul computer, proprio come un mouse. Per interrompere temporaneamente il movimento e le azioni del puntatore, premi `M` nella finestra dell'applicazione.

## Requisiti

- Python 3.
- Webcam funzionante e accessibile al sistema.
- Ambiente desktop con interfaccia grafica; la configurazione Nix fornita include librerie X11 e Tk.
- Dipendenze Python:
  - `opencv-python`
  - `mediapipe`
  - `numpy`
  - `pynput`

Il progetto è configurato per acquisire video a **640 × 360** e richiede una finestra grafica per visualizzare l'interfaccia.

## Installazione e avvio

### Metodo 1: ambiente Python

Clona il repository e apri un terminale nella cartella del progetto:

```bash
git clone <URL_DEL_TUO_REPOSITORY>
cd <NOME_CARTELLA>
```

Crea e attiva un ambiente virtuale:

```bash
python -m venv .venv
source .venv/bin/activate
```

Su Windows, l'attivazione dell'ambiente virtuale si esegue con:

```powershell
.venv\Scripts\Activate.ps1
```

Installa le dipendenze:

```bash
python -m pip install --upgrade pip
python -m pip install opencv-python mediapipe numpy pynput
```

Su Linux potrebbe essere necessario installare anche i componenti di sistema per Tkinter e per il backend grafico X11. Su Debian/Ubuntu, ad esempio:

```bash
sudo apt install python3-tk
```

Avvia il programma:

```bash
python main.py
```

### Metodo 2: Nix

Nel repository è presente una configurazione `mkShell` che prepara Python, un ambiente virtuale `.venv` e alcune librerie necessarie per OpenCV, Tk e Pynput.

Se il file Nix è stato salvato con il nome `shell.nix`, entra nell'ambiente con:

```bash
nix-shell
```

Se invece conserva il nome caricato nel progetto (`shell(20261208-065005).nix`), usa:

```bash
nix-shell 'shell(20261208-065005).nix'
```

All'interno dell'ambiente, installa le dipendenze Python che non sono già disponibili:

```bash
python -m pip install opencv-python mediapipe numpy pynput
```

Quindi avvia:

```bash
python main.py
```

## Modello MediaPipe

Il programma cerca il modello `hand_landmarker.task` nella directory corrente. Se il file non è presente, `main.py` prova a scaricarlo automaticamente dal repository ufficiale dei modelli MediaPipe.

Perciò:

- mantieni `hand_landmarker.task` accanto a `main.py`, oppure
- assicurati che il computer abbia una connessione Internet al primo avvio, così il download automatico può essere completato.

## Struttura del progetto

```text
.
├── main.py                         # Logica di tracking, gesti e mouse virtuale
├── hand_landmarker.task            # Modello MediaPipe Hand Landmarker
├── shell(20261208-065005).nix       # Ambiente di sviluppo Nix
└── README.md                        # Documentazione del progetto
```

## Configurazione

Alcuni parametri principali si trovano nella classe `Config` in `main.py`:

| Parametro | Valore predefinito | Descrizione |
|---|---:|---|
| `W` | `640` | Larghezza del video elaborato |
| `H` | `360` | Altezza del video elaborato |
| `FPS` | `60` | Valore configurato per il frame rate |
| `SIDEBAR_W` | `260` | Larghezza della HUD laterale |
| `MOUSE_ENABLED` | `True` | Abilita il controllo del mouse all'avvio |

La webcam viene aperta usando l'indice `0` (`VideoStream(src=0)`). Se il dispositivo desiderato è associato a un altro indice, modifica questo valore nella funzione `main()`.

## Risoluzione dei problemi

**La webcam non mostra immagini**  
Verifica che sia collegata, che il sistema consenta l'accesso alla fotocamera e che nessun'altra applicazione la stia usando. Se necessario, prova un indice diverso da `0` in `VideoStream(src=0)`.

**Il programma non trova il modello**  
Controlla che `hand_landmarker.task` sia nella directory da cui esegui `main.py`. Se manca, verifica la connessione Internet per consentire il download automatico.

**La finestra grafica non si apre su Linux**  
Verifica di essere in una sessione desktop e che siano disponibili le librerie grafiche richieste da OpenCV, Qt e Tk. La configurazione Nix inclusa aggiunge diverse librerie X11 e Tk.

**Pynput non riesce a controllare il puntatore**  
Controlla che la sessione grafica e il sistema operativo consentano l'invio di eventi di input. Su Linux, il comportamento può dipendere dal backend grafico e dalla sessione in uso.

## Note

- La webcam viene elaborata localmente dall'applicazione. Il codice non implementa registrazione o trasmissione del flusso video.
- La connessione Internet viene usata dal programma per scaricare il modello soltanto quando `hand_landmarker.task` non è già presente.
- Le prestazioni effettive dipendono da webcam, computer, driver e ambiente grafico.

## Licenza

Non è indicata una licenza nei file forniti. Prima di pubblicare il repository, aggiungi un file `LICENSE` e scegli la licenza che desideri applicare al progetto.
