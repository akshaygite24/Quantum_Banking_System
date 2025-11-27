# BB84 Post-Processing Pipeline (Week 8)

This document contains a simple left-to-right flowchart for the Week 8 BB84 post-processing stage.

```mermaid
flowchart LR
    A["Sifted Key from Week 7"] --> B["QBER Calculation (compare sample bits)"]
    B --> C{"QBER < Threshold?<br/>(Threshold = 11% / 0.11)"}
    C -- No --> D["Discard Key & Abort Session"] --> E((End))
    C -- Yes --> F["Error Correction (Reconcile Mismatched Bits)"]
    F --> G["Privacy Amplification (Hash/Compress Key)"]
    G --> H["Final Secret Key (Used in Encryption in Week 9)"]
    H --> E
```

- Threshold note: In this project, the BB84 simulation uses a detection threshold of 0.11 (11%).
- Shapes: Rectangles for steps, diamond for the decision, and a terminator for End.
