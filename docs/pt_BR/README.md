# zsedit

[English (UK)](../../README.md) · **Português (Brasil)**

CLI para editar saves do ZERO Sievert com backup automático. Requer Python 3.11 ou superior.

Instale no Linux ou macOS sem Git ou release:

```sh
curl -fsSL https://raw.githubusercontent.com/pboechat/zsedit/main/install.sh | bash
zsedit --language pt_BR adicionar_item parafuso 100 lampada 2 --armazenamento bau
```

Se já clonou o repositório, execute `bash install.sh` nele. O instalador usa `~/zsedit` quando essa pasta existe; caso contrário, usa `~/.local/share/zsedit`. O venv fica em `<root>/.venv`. Use `ZSEDIT_ROOT` para escolher outro root ou `ZSEDIT_ARCHIVE_URL` para instalar de outro arquivo de código-fonte. O launcher fica em `~/.local/bin/zsedit`; se essa pasta não estiver no `PATH`, execute-o pelo caminho completo.

| Ação | Parâmetros | Efeito |
| --- | --- | --- |
| `adicionar_item` | `<item> <quantidade> [<item> <quantidade> ...] [--armazenamento bau\|inventario] [--indice-bau N]` | Adiciona um ou mais itens; padrão: `chest_0`. |
| `definir_dinheiro` | `<valor>` | Define o dinheiro. |
| `definir_habilidade` | `<habilidade> <nivel>` | Define uma habilidade; `dmr` é um alias. |
| `reparar` | `[tudo\|armas\|armadura\|vida\|necessidades\|radiacao]` | Restaura equipamento, vida, fome e sede; remove radiação. `tudo` inclui todos os alvos. |
| `mostrar` | — | Mostra um resumo do save. |
| `listar_itens` | `[busca]` | Procura IDs e aliases de itens. |
| `listar_saves` | — | Lista os saves encontrados. |

Use `--language pt_BR` (ou `--idioma pt_BR`) antes ou depois da ação. O padrão é `en_GB`. Use `--arquivo-save CAMINHO` para escolher um save. Sem essa opção, a ferramenta usa o save local mais recente; uma cópia do Steam Cloud serve como alternativa. O catálogo inclui IDs e nomes do ZERO Sievert 1.5.2, inclusive da tradução brasileira do jogo; aliases extras cobrem nomes informais. Feche o jogo antes de editar: um salvamento no jogo pode sobrescrever as mudanças.

Atualize o catálogo de uma instalação do jogo com `python tools/build_catalog.py /caminho/para/ZS_vanilla/gamedata`.

Para adicionar outro idioma, crie o catálogo de mensagens com chaves em `src/zsedit/locales/` e os nomes de comandos em `src/zsedit/vocabulary.py`.

Por padrão, os 20 backups mais recentes de cada save são mantidos pela data de criação. Use `--limite-backups 10` para alterar o limite ou `--limite-backups 0` para desativar a rotação e manter todos. A opção funciona antes ou depois da ação. A limpeza ocorre apenas após uma gravação bem-sucedida e só remove backups com o padrão de nomes do zsedit; backups nomeados manualmente são preservados.

As mensagens usam logging com data e hora; os níveis recebem cor quando a saída vai para um terminal.
