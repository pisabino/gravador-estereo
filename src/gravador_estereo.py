"""Gravador de ligações softphone (Windows).

Grava cada ligação num único MP3 estéreo: esquerda = analista (microfone),
direita = cliente (saída de áudio). Pede o número do ticket e registra em
registro_gravacoes.csv e nos metadados do MP3.
"""
from g55.app import main

if __name__ == "__main__":
    main()
