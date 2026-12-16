# Modello MediaPipe Hand Landmarker

`hand_landmarker.task` è il bundle MediaPipe Hand Landmarker Full (float16) di Google: contiene i modelli di rilevamento del palmo e dei landmark. Il bundle tracciato coincide byte per byte sia con il [file Google float16/1](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) sia con il [file nella revisione verificata della scheda LiteRT](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full/tree/74806d5014cdd5bd6ce94a80a0e4e93ae4cf2f9b), collegata dalla [guida Google Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker).

SHA-256: `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`.

La scheda del modello e il PDF originale di Google allegato indicano **Apache License, Version 2.0**. Il file è distribuito senza modifiche, con [copia della licenza](licenses/hand-landmarker-Apache-2.0.txt) e attribuzione a Google. La licenza consente anche l'uso commerciale; in caso di redistribuzione, includi il testo della licenza, conserva gli avvisi applicabili e indica eventuali modifiche. La licenza non concede diritti sui marchi. Questi termini riguardano il modello; la licenza del codice dell'applicazione è separata.

Non avviene alcun download automatico. Se occorre ripristinare il bundle, usa il link sopra, verifica il checksum e posiziona il file accanto a `main.py` oppure passalo con `--model`.
