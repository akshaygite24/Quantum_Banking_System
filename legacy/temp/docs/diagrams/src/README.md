# Diagrams

This folder contains PlantUML sources for the Quantum Banking System diagrams and a helper PowerShell script to render them to PNG images.

## Contents

- `class_diagram.puml`
- `sequence_login.puml`
- `sequence_transfer.puml`
- `use_case.puml`
- `activity_transfer.puml`
- `state_session.puml`
- `component_diagram.puml`
- `render_diagrams.ps1` – renders all `.puml` files in this folder to PNG via Kroki API into `./png/`

## How to render (Windows PowerShell)

1. Open PowerShell in this folder:
   ```powershell
   Set-Location "d:\College\B. Tech\Major Project\Quantum_Banking_System\docs\diagrams"
   ```
2. Run the script (creates `png/` and outputs PNG files):
   ```powershell
   .\render_diagrams.ps1
   ```

Images will appear under:
```
./png/
```

## Notes

- The script uses the public Kroki API (`https://kroki.io/plantuml/png`). For SVG output, change the URL in the script to `/plantuml/svg` and the extension to `.svg`.
- If you prefer offline rendering, install PlantUML locally and run:
  ```powershell
  java -jar plantuml.jar -tpng *.puml
  ```
- Diagrams are based on code and flows in:
  - `app/models.py` (`User`, `Account`, `Transaction`)
  - `app/routes.py` (login, balance, transfer, session policy)
  - `app/services/crypto.py` (simulated BB84 + OTP)
