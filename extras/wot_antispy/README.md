# WoT_AntiSpy (projekt)

## Jak to funguje

| Složka | Účel | Zveřejnit / kopírovat |
|---|---|---|
| `src/` | Pracovní kopie. Tady upravujete a testujete (`src\run_WoT_AntiSpy.cmd`). Při použití zde vzniknou vaše lokální data: `config.psd1`, `logs/`, `backups/`. | Ne |
| `dist/` | Čistý výstup pro zveřejnění, generuje ho `build.cmd`. Obsahuje jen schválené soubory. | **Ano** |
| `dev/` | Jen pro vývoj (staré skripty, soukromé vzory pro kontrolu buildu). | Ne |

## Postup

1. Upravte / otestujte nástroj v `src\` (spuštěním `src\run_WoT_AntiSpy.cmd`).
2. Spusťte `build.cmd` → vznikne `dist\WoT_AntiSpy\` a `dist\WoT_AntiSpy.zip`.
3. Zkopírujte / zveřejněte **jen** `dist\WoT_AntiSpy\` nebo ZIP.

`build.cmd` kopíruje pouze soubory ze seznamu v `build.ps1` (nikdy `config.psd1`, `logs/`, `backups/`) a build zastaví, pokud najde syntaktickou chybu, ne-ASCII znaky ve skriptech, cestu `C:\Users\...`, privátní IP adresu nebo cokoli ze soukromého seznamu `dev\private_patterns.txt`.

> **Pozor:** `src\backups\` obsahuje zálohy pro rollback nainstalované ochrany. Nemažte je, dokud máte ochranu nainstalovanou.
