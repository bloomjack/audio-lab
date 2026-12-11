# 2026-12-11 — REW MCP-коннектор и RTA-проверка

- Найден MCP-коннектор `C:\Users\HOME\.config\kilo\mcp\rew-mcp-server`
  (608 live operations).
- REW 5.40 Beta 155 API запущен: `roomeqwizard.exe -api`, порт 4735.
- Настроено: Java, 176400/32, output EXCL Sonata, input EXCL Cosmos,
  output L, input 1.
- Generator 1 кГц −20 dBFS + RTA 256k BH7, 4 averages, AES17 notch.
- RTA: fundamental −21.21 dBFS, THD −101.63, THD+N −81.38, SNR 81.44,
  ENOB 16.75, clock +7.5 ppm.
- REW не Pro: sweep API HTTP 401; RTA использована как независимая проверка.
- Документ: `docs/rew-verification.md`.
