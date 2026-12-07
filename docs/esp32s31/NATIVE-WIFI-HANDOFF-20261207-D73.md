# HOP DE EXECUÇÃO — ESP32-S31 LINUX | Wi-Fi nativo após D73

**Data de referência:** 07/12/2026. **Checkpoint de código:** D73. **Próxima missão:** D74 — localizar a fronteira em que a recepção deixa de funcionar.

## 1. Missão e autorização

Você é o novo agente responsável por continuar, não reiniciar, a implementação nativa do Wi-Fi no Linux para ESP32-S31. O objetivo imediato é receber e validar o primeiro beacon 802.11 sob controle do Linux; depois scan passivo, integração ao subsistema de rede Linux e evolução funcional. Ainda não recebemos um frame nativo comprovado.

Use **GitHub, Remote Desktop Commander (RDC) e Codex CLI**, com autonomia para analisar, editar, compilar, testar na placa, restaurar, documentar, fazer commits Signed-off-by e push nas branches experimentais. Não solicite confirmações rotineiras já concedidas. Comunique resultados e bloqueios diretamente em português. Não abra PR upstream até consolidar a solução. Não usar ESP-Hosted, GrieferPig ou firmware ESP-IDF como solução operacional; IDF serve exclusivamente de referência experimental do mesmo S31.

Preserve as funcionalidades Linux já qualificadas: Linux 6.18 RV32 XIP, SMP 2 núcleos, NOR/PSRAM, CramFS RO, Ethernet DHCP, USB HS, GPIO cdev, RMT/LED/WS2812, I²C/ES8311, dois CTU CAN FD, reboot, FPU ILP32F/rejeição de D e DMA/alinhamento. Não altere PMU/MPLL/PSRAM para imitar o IDF. Não comprometa a plataforma.

## 2. Contexto obrigatório e fonte da verdade

Leitura inicial, em ordem:

1. [Checkpoint atualizado até D73](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/docs/esp32s31/NATIVE-WIFI-STATUS-20261206.md).
2. [Relatório D73 — COEX sobre WIFIPWR](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/wifi-runtime-worker-coex-on-wifipwr-d73.md).
3. [D68-C — receptor IDF comprovado](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/wifi-idf-rx-reference-d68c.md) e [comparação dos 17 registradores](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/d68-c/compare-v1.tsv).
4. [D70-A — rota de clock em referência IDF receptora](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/wifi-runtime-worker-lp-route-d70a.md), [D71 — auditoria da rota](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/wifi-runtime-worker-wifipwr-route-d71-audit.md), [D72 — gate WIFIPWR](https://github.com/gnfranco/esp-linux-bsp/blob/dceae2d9a0d605bc9ccca5241368c3b3a6d58e84/experiments/s31-native-radio/wifi-runtime-worker-wifipwr-gate-d72.md).
5. Relatórios anteriores sob `experiments/s31-native-radio/`, conforme necessidade. O antigo NATIVE-WIFI-HANDOFF-20261201.md é histórico; Orion, falta de SDK e pressupostos de etapas antigas estão superados.

| Repositório | Branch experimental | Commit de código D73 publicado |
|---|---|---|
| gnfranco/linux | experiment/s31-native-wifi-irq-broker | c95c510c989b6018bc60100287aa27bb6bac1a99 |
| gnfranco/esp-linux-bsp | experiment/s31-native-wifi-task-lifecycle | dceae2d9a0d605bc9ccca5241368c3b3a6d58e84 |

O BSP pode ter commit posterior exclusivamente de documentação deste HOP. Confira HEAD, git status, branches e remoto antes de editar. Em 07/12 os worktrees estavam limpos em arquivos rastreados; havia dois diretórios __pycache__ não rastreados no BSP, não incluí-los em commits. Não usar reset destrutivo nem apagar evidências.

## 3. Infraestrutura (reutilizar)

**Linvora-dev** — usuário node; RDC `0b5e2203-3030-4a2c-a2b8-cc9b2be36a2e`.

```bash
R=$HOME/deps/s31-research/wifi-first-20261127
K=$HOME/projects/linux-s31
B=$HOME/worktrees/s31-wifi-task-lifecycle
E=$B/experiments/s31-native-radio
O=$R/wifi-reserve-kbuild-01
D73=$R/d73-coex
SDK=$HOME/d68-c-sdk
```

O build RV32 XIP, GCC e host tools estão instalados. Raiz de pesquisa com ~2,1 GiB livres na última conferência; RAM disponível ~1,5 GiB, swap em uso. Evitar clones, builds paralelos desnecessários, reinstalação e downloads grandes. **Todos os builds e QA computacional no Linvora-dev.**

**W510** — usuário gnfranco; RDC `ccadfe09-e4bf-439e-8dfd-709601759394`. UART `/dev/ttyUSB0`; monitor Wi-Fi independente `wlp6s0`, canal 7, 2442 MHz. RDC com sudo; use `/usr/sbin/iw`. Bancada:

```bash
Q=$HOME/source/esp32s31-bench/qualification-20261204
```

D73 em `$Q/d73-coex`. Em 07/12: UART livre (fuser rc=1), runtime original restaurado, monitor administrado no canal 7, ~56 GiB livres em /home e ~630 MiB de RAM disponível. **W510 somente para acesso físico, monitor e preparação leve.** Orion não existe mais operacionalmente, não tente acessá-lo. Se RDC retornar call_id pendente, consultar o resultado, não repetir uma chamada com efeitos. Não reiniciar W510 durante gravação/restauração; o ensaio é destacado e usa rollback com trap.

**SDK ESP-IDF existente e qualificado** (não instalar novamente):
- `$SDK/esp-idf`, HEAD `08e0d30a74ad0bfd5a34933142b80f45619ee410`, target esp32s31, IDF 6.2.
- `$SDK/build-env.sh`, toolchain/venv em `$SDK/tools` e `$SDK/venv`; cache de build `$SDK/build`.
- Projeto usado `$R/d68-c/reference-app`; fontes publicáveis em `$E/d68-c/reference-app`. Consulte provenance e compare antes de editar. `$R/d70-a/idf` contém `reference.d70.c`, patch, binário, pacote delta e evidências; `$R/d70-a/idf/evidence/reference-capture.log`. D68-C/D70-A recebendo de verdade: preservar os originais e reutilizar os ambientes existentes. Use `source "$SDK/build-env.sh"` em subshell dedicado (o script redefine R para a raiz D68-C), e o build já configurado após conferir caminhos/target, não um SDK diferente.
- Acervo histórico (se necessário): `/home/node/deps/archives/esp32s31/orion-20261202/bancada-s31.tar.gz`, ELF oráculo, libs/headers parciais. Mantenha proprietários e disassembly bruto privados.

### Codex CLI (tarefas de engenharia elaboradas)

Execute em bash -lc no Linvora-dev, cwd exclusivo sob pesquisa (por exemplo `$R/d74-audit`), prompt em arquivo, stdin /dev/null, stdout/stderr/status separados. Exemplo para auditoria somente leitura:

```bash
umask 077
mkdir -p "$R/d74-audit"
cd "$R/d74-audit"
# Grave audit-task.txt especificando escopo, fontes e critérios GO/NO-GO.
nohup bash -c 'timeout 300s codex exec --sandbox read-only --skip-git-repo-check "$(cat audit-task.txt)" </dev/null >audit.log 2>audit.err; echo $? >audit.status' >audit.nohup 2>&1 </dev/null &
```

Para implementação use `--sandbox workspace-write --add-dir "$K" --add-dir "$B"`, escopo fiel à auditoria. Timeout é 300 s. Se expirar, inspecione diff e logs, inclusive session id em stderr; retome a sessão com solicitação focada se necessário em vez de repetir investigação inteira. Não confunda falta de conclusão textual com ausência de patch. Sempre revise e valide por fora do sandbox Codex. D73 LeakSanitizer falhou devido a ptrace no sandbox, não por defeito do código; rerun independente com ASan/UBSan e detect_leaks=0 passou.

## 4. Progresso e fatos estabelecidos

- D66: FE RX liberado e restaurado; 2947 beacons externos, zero DMA nativo.
- D67: sniffer MAC `0x201040e4`, `0001e7c0 -> 0003e7c0 -> 0003e6c0 -> 0003e440` e inversa; 3111 beacons externos, zero DMA.
- D68-A: PRE, POST_RX e POST_WINDOW read-only de 17 palavras, 51/51 válidas, 3006 beacons externos, sem mudança DMA. LOCK_UNKNOWN.
- D68-C: firmware IDF passivo S31 canal 7 (2442 MHz), **um beacon efetivamente validado** por callback tipo/subtipo/canal/comprimento. Não é suposição de recepção. D70-A repetiu com um beacon comprovado e rota de clock Wi-Fi medida.
- D69: COEX bit 1 isolado, gate 4 -> 6 -> 4; seguro, sem frame.
- D70-A: IDF route=1 (RC_SLOW, divisor codificado 0), gate=7; Linux route=0, gate=4. D70-B observou root; D70-B2 demonstrou atividade fresca do RC_SLOW pelo TIMG0 (não confundir ready de calibração one-shot com liveness).
- D71: rota Wi-Fi `0x2010f00c` 0 -> 1 -> 0, gate=4.
- D72: WIFIPWR bit 0 `0x2010f018` 4 -> 5 -> 4 com rota=1, inversa antes da rota. Uma primeira tentativa recusou antes de experimental stores por falta de variação fresh PRE (cinco contagens 263); única repetição idêntica qualificada. 2261 beacons externos, zero DMA, rollback integral. Não relaxar guardas diante de recusa de atividade.
- **D73**: novo opt-in `esp,phy-mac-on-rx-coex-on-wifipwr-trial`, exige D72, que exige D71/TIMG0. Exclui D69 COEX. COEX tem lease próprio e bloqueio de incerteza, diferente do D69. Ordem FE liberado, rota 0 -> 1, WIFIPWR 4 -> 5, COEX 5 -> 7, RX hold, disable verificado, COEX 7 -> 5, WIFIPWR 5 -> 4, rota 1 -> 0 e FE restaurado. Cada mudança é de um bit, pares exatos e reversíveis; janela local de 4 s mantida. Sem escritas extras de RF/PLL/analog/force/map/root/selector COEX.

### Resultado físico D73

- Admissão: margem local 2.898.150 µs; margem de sessão 34.324 ms. COEX set/inverse 168,664/128,570 ms.
- 15/15 pares estáveis, 51/51 palavras PHY válidas, vetor PRE/POST_RX/POST_WINDOW difere exclusivamente no gate 4/7/7. Rota 1 durante RX, map 66660000, force 4, root 04000000, probe=0, power=40000000.
- 15/15 TIMG0 válidos, PRE 263/262/263/262/262, atividade fresh observada. Hold solicitado 200.000 µs, worker elapsed 690.716 µs. intervalo POST_RX pair end até POST_WINDOW 218.734.375 ns.
- 1665 beacons externos, zero perdas do monitor. Zero alteração nos controles dos descritores e buffers DMA. `no-frame-evidence`. LOCK_UNKNOWN.
- Flash original integral, runtime original e UART livre verificados. **O ensaio original teve FINAL_STATUS=1**, pois duas mensagens do driver MMC `Unexpected interrupt latency` intercalaram registros deferred e o parser antigo exigia adjacência de linhas físicas. Aviso também já ocorreu em D71. Corrigimos apenas o parser D73 para ordenar protocolo ignorando exclusivamente essa mensagem timestamped exata, preservando captura bruta, warnings e status original. O replay independente sobre a captura original passou. Não afirmar regressão MMC funcional ausente (não foi testada nesta etapa) nem regravar só para alterar código de saída.
- `D73_COEX_ON_WIFIPWR_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE`. Não é PASS funcional de Wi-Fi.

### Diferencial operacional

D73 igualou **somente** rota de clock Wi-Fi, gate LPCON e map aos do IDF receptor. Não igualou todo o PHY nem demonstrou entrega física do clock. O gate tardio COEX sobre D72 não é suficiente. O papel do ciclo de inicialização anterior continua aberto.

Vetor D73 em ordem v1 (gate 4/7/7, os demais iguais):
`5dc00000/ffff0000/91580002/ffffffff/ffffffff/ffff0000/c0000000/10201002/64646400/001be7ff/0000000{4|7}/66660000/00780369/00200a61/2900e448/0000f7ff/00002004`.

Endereços em ordem: 2070401c, 20704184, 207041c8, 207041cc, 207041d0, 207041d4, 20704208, 20109c04, 20109c0c, 20109c14, 2010f018, 2010f020, 2010f800, 2010f804, 2010f818, 2010f81c, 2010f820. Valores ffffffff em PMU_CLK_STATE1/2 são legítimos.

Diferenças remanescentes entre D73 POST_RX e o vetor D68-C IDF receptor (não confundir com snapshot IDF durante calibração):

| Endereço | Linux D73 | IDF D68-C | Observação |
|---|---|---|---|
| 2070401c | 5dc00000 | 19c00000 | MPLL/I2C, preservação PSRAM/política Linux |
| 207041d4 | ffff0000 | 33330000 | PMU digital, não RFPLL lock |
| 20109c04 | 10201002 | 00201002 | SEC_APB bit 28 |
| 20109c14 | 001be7ff | 0038e7ff | BT_APB/BTBB bits 16/17, FE_DAC bit 21 deliberadamente off no Linux |
| 2010f800 | 00780369 | 012f0669 | ANA controller, não copiar |
| 2010f804 | 00200a61 | 00c2026b | ANA controller, não copiar |
| 2010f818 | 2900e448 | 2900e444 | ANA config |
| 2010f81c | 0000f7ff | 00fffff7 | ANA config |
| 2010f820 | 00002004 | 0003fa04 | ANA config |

O gate LPCON 2010f018 agora =7 em RX, map 66660000, rota 2010f00c=1. O seletor/divisor **independente** COEX a 0x2010f008 ainda não foi medido no IDF receptor; não assumir causa nem habilitá-lo às cegas. Header oficial S31 `modem_lpcon_reg.h`, LL `modem_lpcon_ll.h`, `modem_clock_impl.c`, `modem_clock_hal.c` e `modem_clock.c` documentam a diferença gate/source/map/force. Hashes no D73.

Não existe indicador oficialmente comprovado de lock efetivo do RFPLL nas fontes S31 auditadas. Charge-pump DONE, frequency-calibration DONE, ANA-I2C BUSY, hop done e estados PMU digitais NÃO equivalem a lock real, nem provam LO em 2442 MHz. `phy_track_pll_init` instala timer periódico de 1 s; tracking altera calibração e compensação térmica; `phy_wait_freq_hw_hop_done` encaminha para `phy_wait_freq_set_busy_new`. Não chamar tracking ou escrever RFPLL/VCO/SDM/AGC/PBUS sem evidência causal S31.

## 5. D74 — próximo objetivo: localizar o ponto de perda

Após D73, a pergunta de maior valor é **o PHY/BB não detecta pacotes, ou detecta mas não os entrega ao MAC/DMA?** Não avançar para novas escritas por tentativa e erro.

1. Faça auditoria Codex read-only, dirigida a fontes/headers/HAL/ELF do **S31 específico** e histórico local dos experimentos de RX/BB/MAC/DMA. Identifique candidatos de observabilidade de detecção de pacote/preamble, AGC/RSSI, eventos de RX do BB, handoff BB→MAC, estado/eventos descritores DMA, incluindo read-only versus read-to-clear/latch/side effects/ownership/reset. Compare também o COEX seletor/divisor 0x2010f008 e diferenças de lifecycle se causalidade for sustentada. Não importar offsets de outro ESP sem confirmação S31.
2. Escolha um único discriminante ou pequeno conjunto coerente de leituras comprovadamente seguras. Para cada candidato registre símbolo, endereço, máscara, semântica, versão da fonte/hash, condições de acesso, se persistente ou transitório. Sem leitura especulativa de endereços não mapeados; sem clear/ack/reset ou escrita de setup para suposto contador. Se a semântica de evento não for demonstrada, use a referência primeiro, não alegue ausência de detecção.
3. D74-A (caso indicado pela auditoria): **IDF passivo comprovado** canal 7, callback valida ao menos beacon (tipo/subtipo/canal/comprimento), com captura correlacionada temporalmente ao recebimento. Use PRE/POST e amostragem limitada apropriada ao evento (três snapshots estáticos podem perder pulsos curtos). Registre validade, timing, hashes, revisão silício, XTAL, biblioteca PHY/init data, versão do IDF. Um indicador deve provar significado em RX real, não apenas durante calibração. Sem associação, active scan, probe request ou TX deliberado. A calibração oficial pode emitir RF; não alegar ausência de RF sem medição.
4. D74-B (após referência discriminante): mesmo indicador no Linux D73, default-off opt-in e coleta **somente leitura adicional**, guardada por ownership, lease, clock, potência, estado e deadlines. Reutilize a janela comprovada (não ampliar timeout nem modificar stores D73). Compare estados equivalentes, snapshots e DMA com monitor independente. Se necessário, recuse por falta de orçamento em vez de relaxar. Mantenha lógica legacy, roteiros e parsers robustos a printk não relacionado, sem ignorar erro real de hardware.
5. Interprete: indicador BB válido/ativo e DMA vazio = priorizar fronteira BB/MAC, filtro e descritores; indicador validado no IDF mas não observado no Linux apesar de evidência RF = priorizar PHY/LO/AGC/detecção e lifecycle (sem inferir lock). Estado transitório ou mal conhecido = inconclusivo, não declarar ausência. Se não houver candidato read-only causal seguro, documentar NO-GO e selecionar a próxima auditoria discriminante. Não realizar uma sequência de ensaios repetitivos sem ganho.
6. Só depois de encontrar divergência causal específica projetar experimento isolado, reversível, testado. Primeiro beacon só se evidência real de bytes/descritor decodificar frame 802.11 management subtype beacon, comprimento/estrutura e canal coerentes; `raw-candidate` não é sucesso funcional.

## 6. Compilação, QA e controles de software

Reutilize o build RV32 XIP existente, PATH/compilador exatos:

```bash
export PATH="$HOME/deps/s31-host-tools/root/usr/bin:$PATH"
make -C "$K" O="$O" ARCH=riscv \
  CROSS_COMPILE="$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-" \
  -j3 xipImage
export ASAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1
python3 -B "$E/test-wifi-worker-bb-clear.py" "$K"
for t in test-wifi-d70b2-xtal-restore.py test-wifi-rx-timg0.py \
         test-wifi-rx-lp-root.py test_d68_snapshot.py test-wifi-d71-route.py; do
  python3 -B "$E/$t" "$K"
done
for t in test_validate_d65.py test_validate_d68.py test_validate_d69.py \
         test_validate_d70.py test_validate_d70b2.py test_validate_d71.py \
         test_validate_d72.py test_validate_d73.py; do
  python3 -B "$E/$t"
done
python3 -B "$E/d68-c/test-validate-reference.py"
git -C "$K" diff --check
git -C "$B" diff --check
git -C "$K" diff | "$K/scripts/checkpatch.pl" --strict --no-tree --no-signoff -
```

D73: 120 marcadores PASS (118 legacy preservados + 2 D73), otimizado e ASan/UBSan. Modelos focados e parsers, strict checkpatch zero erros/avisos e build XIP PASS. Compare marcadores inteiros com `$D73/model.log`; acrescente testes focados e mutações negativas ao novo experimento. Garanta sem alterações não relacionadas, overlay default-off e diff de DTS só da nova propriedade. Funções importantes em `drivers/soc/esp32s31-wifi-irq.c`: `s31_prepared_check_hw`, `s31_d72_live`, `s31_d71_read`, `s31_d73_transition`, `s31_d73_inverse`, `s31_rx_phy_capture`, `s31_worker_mac_rx_window_trial`. Não relaxar leases exatos, estado incerto impede inversos de nível inferior. A sequência D73 deve permanecer intacta.

Reutilize `$D73/qa.sh`, `final-qa.sh`, `build.sh`, `prepare-package.py`, `package.sh`, `stage/` e scripts da bancada, adaptando apenas ao experimento. Fase de parser anterior à correção do MMC no pacote D73 não é a versão final do repositório; copie parsers/testes atualizados de $E, preserve manifesto e arquivo original. `model-input.sha` é o conjunto original pré-build (dois arquivos parser modificados depois; `mmc-replay-parser.sha` registra hashes da correção). Não sobrescrever evidência.

## 7. Bancada física e evidências

Conferir UART livre, não haver outra operação; assegurar backup completo e hashes da candidata, verificar o digest original antes de gravar, monitor independente no canal 7, gravar spans necessários, verificar digest integral da candidata, executar ensaio com timeouts e guardas, restaurar todos os spans modificados, verificar SHA-256 integral dos 16 MiB, boot/runtime originais, liberar UART, encerrar monitor e arquivar manifesto. Reutilize `$Q/d73-coex/launch-guarded.sh`, `observe-bench.sh`, `bench.sh`, `run-owner.py`, scripts IDF D70-A para referência. Use diretório novo por tentativa, não sobrescrever logs. `systemd-inhibit` e script destacado, não reiniciar durante flash/rollback. Só repetir tentativa se evidência justificável, após confirmar restauração.

Preferir delta bsdiff/bspatch em Linvora sobre candidata disponível no W510, verificação independente dos hashes, transferência em chunks base64 por RDC (por ex. 250 linhas por chunk), recompor com SHA verificado. Evitar retransmitir imagens completas e builds no W510.

Hashes D73:
- original 16 MiB: `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
- XIP: `f7a5694891353dc007cf7a789a18ba6193356ef298234ed551507332e479b4db`
- candidate kernel padded: `887f8bc0abfb41b4367a886b98c98c65d4efc81a64c1ecb6b93d544f60f2de12`
- candidate DTB: `80df471c17743e102840315ed018031214a07c1bcde7ad95dfca20956bea18b0`
- candidate SPL: `48976fba08c0bbbf824c6fafc45f01f89a1f70791cb03989b3d156d09871ae1f`
- candidate full: `591a3df071ec1625a3509995736bf0cdb05e1001279b57afec4d70ab02c5c044`
- pacote D73: `f66294c7ded5d24cbccdee78e126e1c063498f09951e13aff8f135dc5e1c3b47`
- evidência D73: `3fe5ffe4213334f1a5901b675451675bd7d25f581b05056772eee520c93db853`; 27/27 arquivos verificados no W510 e Linvora.

No Linvora: `$R/d73-coex/evidence/terminal-dmesg.log`, `independent-d73.log`, `evidence.tar.gz`, `audit.log`, `implementation.err`, `final-qa.log` e `stage/SPAN-SHA256SUMS`. Replay independente (usar terminal-dmesg, não owner.log que duplica linhas):

```bash
log="$D73/evidence/terminal-dmesg.log"
base=$(sed -n 's/.*S31_RX_DMA_PREP base=\(0x[0-9a-f]*\).*/\1/p' "$log" | head -1)
PYTHONDONTWRITEBYTECODE=1 python3 -B "$E/validate_d73.py" --native "$log" --base "$base"
```

## 8. Disciplina de engenharia e organização

Um objetivo discriminante por ensaio, decisões baseadas em fontes específicas do S31, mudanças pequenas e reversíveis, guardas de execução/isolamento, QA antes de bancada, preservar evidências e hashes, distinguir PASS de execução/segurança de PASS funcional. Não publicar libs proprietárias, disassemblies brutos, credenciais, identidades da rede doméstica nem logs brutos. Documentar sintomas inesperados e limitações com honestidade. GitHub como memória persistente: relatório técnico do experimento e atualização do checkpoint, commits Signed-off-by e push após qualificação na branch experimental. Sem PR upstream até consolidação.

**Comece agora:** confirme os commits, caminhos e bancada; examine os recursos D68-C/D70-A e D73; rode a auditoria dirigida D74 e implemente o primeiro discriminante seguro. Prossiga com a execução enquanto houver trabalho autorizado e não houver bloqueio real. Não repita D66–D73 sem justificativa. O objetivo continua sendo receber o primeiro beacon sob Linux nativo. Vamos fazer esse Wi-Fi funcionar!
