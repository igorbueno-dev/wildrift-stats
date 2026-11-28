#!/usr/bin/env bash
# Uso: scripts/salvar.sh "<mensagem do commit>" <caminho>...
# Faz commit só se algo mudou e empurra com rebase e novas tentativas: um push do dono durante a coleta
# não pode derrubar o dia (a Tencent só serve o dia corrente).
set -euo pipefail
mensagem="$1"; shift
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- "$@"
if git diff --cached --quiet; then
  echo "nada mudou em: $*"
  exit 0
fi
git commit -q -F - <<EOF
$mensagem
EOF
for tentativa in 1 2 3; do
  if git pull -q --rebase origin main && git push -q origin HEAD:main; then
    echo "salvo: $mensagem"
    exit 0
  fi
  git rebase --abort 2>/dev/null || true  # um rebase com conflito fica pela metade e faria as tentativas seguintes falharem na hora
  echo "::warning::push recusado (tentativa $tentativa), tentando de novo"
  sleep $((tentativa * 10))
done
echo "::error::não consegui salvar '$mensagem' depois de 3 tentativas"
exit 1
