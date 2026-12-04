# 05. Целевая функция (`objective.py`)

$$J = 0.35 \cdot \tilde{W} + 0.25 \cdot \tilde{Q} + 0.20 \cdot \tilde{T} + 0.10 \cdot \tilde{S}_{\text{spill}} + 0.10 \cdot \tilde{D}_{\text{dep}} + 0.5 \cdot r_{\text{unfin}}$$
где величины нормированы на базовые значения (с защитой от нуля `max(1.0, base)`), $r_{\text{unfin}}$ — доля незавершённых поездок, а при падении пропускной способности $> 5\%$ добавляется штраф.
