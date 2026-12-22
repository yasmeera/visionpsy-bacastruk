#!/usr/bin/env bash
# BacaStruk setup: downloads llama.cpp (pinned) + official QVAC VisionPsy2-850M GGUF.
set -euo pipefail
cd "$(dirname "$0")"
LLAMA_TAG=b13638
mkdir -p bin models
if [ ! -x "bin/llama-$LLAMA_TAG/llama-mtmd-cli" ]; then
  echo "Downloading llama.cpp $LLAMA_TAG (ubuntu x64)..."
  curl -sL -o bin/llama.tar.gz "https://github.com/ggml-org/llama.cpp/releases/download/$LLAMA_TAG/llama-$LLAMA_TAG-bin-ubuntu-x64.tar.gz"
  tar xzf bin/llama.tar.gz -C bin
fi
[ -f models/model.gguf ] || curl -sL -o models/model.gguf \
  "https://huggingface.co/qvac/VisionPsy2-850M-GGUF/resolve/main/VisionPsy2-850M-q4_k_m-imat.gguf"
[ -f models/mmproj.gguf ] || curl -sL -o models/mmproj.gguf \
  "https://huggingface.co/qvac/VisionPsy2-850M-GGUF/resolve/main/mmproj-VisionPsy2-850M-q8.gguf"
echo "Done. Try: python3 bacastruk.py receipt examples/receipt.png"
