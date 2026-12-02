import shutil
import subprocess
import wave

import numpy as np
from loguru import logger

TAXA = 44100

# Cada som tem seu ganho: o de erro usa onda quadrada (mais "aspera" e forte), entao precisa ser bem mais baixo
GANHOS = {"pronto": 1.0, "erro": 0.4, "ponto": 0.9, "meta": 1.0}


def _nota(frequencia, duracao_s, forma="seno", ataque_s=0.005):
    """Uma nota com decaimento suave (evita estalos no inicio e no fim)."""

    t = np.linspace(0, duracao_s, int(TAXA * duracao_s), endpoint=False)
    fase = 2 * np.pi * frequencia * t

    if forma == "quadrada":
        onda = np.sign(np.sin(fase)) * 0.6 + np.sin(fase) * 0.4
    else:
        onda = np.sin(fase) + 0.3 * np.sin(2 * fase)

    envelope = np.minimum(1, t / ataque_s) * np.exp(-3 * t / duracao_s)
    return onda * envelope


def _sequencia(*notas):
    return np.concatenate(notas)


def _criar_sons():
    return {
        # Duas notas subindo, curtas e brilhantes: "pronto, pode comecar"
        "pronto": _sequencia(_nota(659, 0.09), _nota(988, 0.16)),
        # Duas notas graves descendo com timbre "aspero": "saiu do quadro"
        "erro": _sequencia(_nota(300, 0.14, "quadrada"), _nota(200, 0.26, "quadrada")),
        # Um toque unico, medio e seco: "mais um ponto" (menos alegre que o "pronto")
        "ponto": _nota(440, 0.10),
        # Arpejo subindo com final longo: vitoria
        "meta": _sequencia(_nota(523, 0.12), _nota(659, 0.12), _nota(784, 0.12), _nota(1047, 0.45)),
    }


class Sons:
    """Toca os efeitos sonoros. Uma tecla liga/desliga; sem placa de som o programa segue em silencio."""

    def __init__(self, ativo=True, volume=0.4):
        self.ativo = ativo
        self.volume = volume
        self._sons = None
        self._disponivel = True

    def definir_tempo(self, timestamp_ms):
        """So o gravador de sons usa o tempo do video."""

    def alternar(self):
        self.ativo = not self.ativo
        logger.info(f"Sons {'ligados' if self.ativo else 'desligados'}")

    def tocar(self, nome):

        if not self.ativo or not self._disponivel:
            return

        try:
            import sounddevice as sd

            if self._sons is None:
                self._sons = _criar_sons()

            # play() nao bloqueia o video; um som novo interrompe o anterior (a meta se sobrepoe ao "ponto")
            sd.play((self._sons[nome] * self.volume * GANHOS[nome]).astype(np.float32), TAXA)
        except Exception:
            self._disponivel = False
            logger.exception("Sem saida de audio: os sons foram desativados")


class GravadorSons(Sons):
    """Em vez de tocar, anota quando cada som aconteceria no video (para virar a trilha de audio do arquivo gerado)."""

    def __init__(self, volume=0.4):
        super().__init__(ativo=True, volume=volume)
        self.eventos = []
        self._tempo_ms = 0

    def definir_tempo(self, timestamp_ms):
        self._tempo_ms = timestamp_ms

    def tocar(self, nome):
        self.eventos.append((self._tempo_ms, nome))


def ffmpeg_disponivel():
    return shutil.which("ffmpeg") is not None


def _renderizar_trilha(eventos, duracao_s, volume):
    """Monta o audio inteiro do video; como ao vivo, um som novo corta o anterior."""

    sons = _criar_sons()
    trilha = np.zeros(int(duracao_s * TAXA) + 1, dtype=np.float32)

    for i, (tempo_ms, nome) in enumerate(eventos):
        inicio = int(tempo_ms / 1000 * TAXA)
        fim = int(eventos[i + 1][0] / 1000 * TAXA) if i + 1 < len(eventos) else len(trilha)
        trecho = (sons[nome] * volume * GANHOS[nome])[: max(0, fim - inicio)]
        trilha[inicio:inicio + len(trecho)] += trecho[: len(trilha) - inicio]

    return (np.clip(trilha, -1, 1) * 32767).astype(np.int16)


def adicionar_audio_ao_video(video, eventos, duracao_s, volume):
    """Junta a trilha dos sons ao video (via ffmpeg). Em caso de erro, o video sem som continua intacto."""

    wav = video.with_suffix(".som.wav")
    temporario = video.with_suffix(".som.mp4")

    with wave.open(str(wav), "wb") as arquivo:
        arquivo.setnchannels(1)
        arquivo.setsampwidth(2)
        arquivo.setframerate(TAXA)
        arquivo.writeframes(_renderizar_trilha(eventos, duracao_s, volume).tobytes())

    try:
        # H.264 primeiro (toca em qualquer player/navegador); se o ffmpeg nao tiver o codec, so copia o video
        for codec_video in (["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18"], ["-c:v", "copy"]):
            comando = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav),
                       "-map", "0:v", "-map", "1:a", *codec_video, "-c:a", "aac", "-b:a", "128k",
                       "-t", f"{duracao_s:.3f}", "-movflags", "+faststart", str(temporario)]

            if subprocess.run(comando, capture_output=True).returncode == 0:
                temporario.replace(video)
                return True

        logger.error("O ffmpeg nao conseguiu juntar o audio; o video foi mantido sem som")
        return False
    finally:
        wav.unlink(missing_ok=True)
        temporario.unlink(missing_ok=True)
