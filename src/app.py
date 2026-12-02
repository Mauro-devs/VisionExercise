import math
import time

import cv2
import mediapipe as mp
from loguru import logger

from src.banco.repositorio import salvar_treino
from src.config import obter_configuracoes
from src.desempenho import montar_resultado
from src.desenho import desenhar_texto_centralizado
from src.exercicios import EXERCICIOS, SessaoExercicio
from src.fonte import abrir_fonte
from src.gestos import GESTOS_EXERCICIOS, ConfirmadorGesto, extrair_gesto
from src.modelos.carregar import criar_opcoes
from src.pose import processar_pose
from src.sons import GravadorSons, Sons, adicionar_audio_ao_video


class App:
    """Guarda o estado da execucao e trata cada quadro conforme o modo atual."""

    def __init__(self, landmarker, reconhecedor, exercicio_inicial=None, meta=None, tempo_posicionamento_s=3, mostrar_dicas=True, sons=None):

        self.landmarker = landmarker
        self.reconhecedor = reconhecedor
        self.confirmador = ConfirmadorGesto()
        self.inicio_posicionamento_ms = None
        self.mostrar_marcacoes = True
        self.tempo_posicionamento_s = tempo_posicionamento_s
        self.meta = meta
        self.mostrar_dicas = mostrar_dicas
        self.sons = sons or Sons(ativo=False)
        self.pronto_anunciado = False
        self.estava_pausado = False
        self.resultados = []

        if exercicio_inicial:
            self.modo = "exercicio"
            self.sessao = SessaoExercicio(EXERCICIOS[exercicio_inicial], meta)
        else:
            self.modo = "escolha"
            self.sessao = None

    def processar_quadro(self, frame, imagem_np, timestamp):

        self.sons.definir_tempo(timestamp)

        if self.modo == "escolha":
            self._escolha(frame, imagem_np, timestamp)
        elif self.modo == "posicionamento":
            self._posicionamento(frame, imagem_np, timestamp)
        else:
            self._exercicio(frame, imagem_np, timestamp)

        if self.modo != "escolha" and self.mostrar_dicas:
            desenhar_texto_centralizado(frame, "B: trocar exercicio", 0.93)
            desenhar_texto_centralizado(frame, "A: esqueleto", 0.89)
            desenhar_texto_centralizado(frame, f"S: som {'ligado' if self.sons.ativo else 'desligado'}", 0.85)

    def tratar_tecla(self, tecla) -> bool:
        """Devolve False quando o usuario pediu para sair."""

        if tecla == ord("q"):
            return False

        if tecla == ord("b") and self.modo != "escolha":
            self.finalizar_sessao()
            self.modo = "escolha"
            self.sessao = None
            self.confirmador = ConfirmadorGesto()
            self.pronto_anunciado = False
            self.estava_pausado = False
            logger.info("Voltando para a escolha do exercicio")

        if tecla == ord("a"):
            self.mostrar_marcacoes = not self.mostrar_marcacoes

        if tecla == ord("s"):
            self.sons.alternar()

        return True

    def finalizar_sessao(self):
        """Guarda o resumo do exercicio atual (so se alguma repeticao foi feita)."""

        if self.sessao is None or self.sessao.desempenho.repeticoes == 0:
            return

        self.resultados.append(montar_resultado(self.sessao.exercicio.nome, self.sessao.desempenho, self.meta))
        self.sessao = None

    def _escolha(self, frame, imagem_np, timestamp):

        resultado_gesto = self.reconhecedor.recognize_for_video(imagem_np, timestamp)
        gesto, confianca = extrair_gesto(resultado_gesto)
        exercicio_escolhido = self.confirmador.atualizar(gesto, confianca, timestamp)

        desenhar_texto_centralizado(frame, "Escolha o exercicio", 0.10)
        desenhar_texto_centralizado(frame, "1 dedo: agachamento", 0.16)
        desenhar_texto_centralizado(frame, "2 dedos: flexao", 0.22)

        if self.confirmador.gesto_atual:
            nome = GESTOS_EXERCICIOS[self.confirmador.gesto_atual]
            desenhar_texto_centralizado(frame, f"{nome}: {self.confirmador.progresso:.0%}", 0.30, (0, 255, 255))

        if exercicio_escolhido:
            self.sessao = SessaoExercicio(EXERCICIOS[exercicio_escolhido], self.meta)
            self.inicio_posicionamento_ms = timestamp
            self.modo = "posicionamento"
            logger.info(f"Exercicio escolhido: {self.sessao.exercicio.nome}")

    def _posicionamento(self, frame, imagem_np, timestamp):

        # A pose ja roda durante a contagem para o contador ver a pessoa em pe antes do inicio
        processar_pose(self.landmarker, self.mostrar_marcacoes, imagem_np, timestamp, frame, self.sessao, exibir_resultado=False)

        # Se o corpo ficou fora do quadro ou na postura errada por 1 s, a contagem recomeca quando a pessoa se posicionar
        if self.sessao.monitor.pausado:
            self.inicio_posicionamento_ms = timestamp

        restante = self.tempo_posicionamento_s - (timestamp - self.inicio_posicionamento_ms) / 1000

        if restante <= 0:
            self.sessao.contador.zerar_contagem()
            self.sessao.desempenho.iniciar(timestamp)
            self.modo = "exercicio"
            self.pronto_anunciado = True
            self.estava_pausado = False
            self.sons.tocar("pronto")
        else:
            desenhar_texto_centralizado(frame, self.sessao.exercicio.nome, 0.10)
            desenhar_texto_centralizado(frame, "Posicione-se", 0.20)
            desenhar_texto_centralizado(frame, str(math.ceil(restante)), 0.35, (0, 255, 255), 2.5)

    def _tocar_sons(self, corpo_valido, repeticoes_antes):

        pausado = self.sessao.monitor.pausado

        # Com --exercicio nao ha contagem regressiva: "pronto" toca quando o corpo e visto pela primeira vez
        if not self.pronto_anunciado and corpo_valido:
            self.pronto_anunciado = True
            self.sons.tocar("pronto")

        # O monitor so pausa depois de 1 s fora do quadro, entao um tremor rapido nao dispara o erro
        elif pausado and not self.estava_pausado:
            self.sons.tocar("erro")

        elif self.estava_pausado and not pausado:
            self.sons.tocar("pronto")

        self.estava_pausado = pausado

        repeticoes = self.sessao.contador.contador

        if repeticoes > repeticoes_antes:
            meta = self.sessao.meta
            self.sons.tocar("meta" if meta and repeticoes == meta.repeticoes else "ponto")

    def _exercicio(self, frame, imagem_np, timestamp):

        # Sem posicionamento (--exercicio), o treino comeca no primeiro quadro
        if self.sessao.desempenho.inicio_ms is None:
            self.sessao.desempenho.iniciar(timestamp)

        repeticoes_antes = self.sessao.contador.contador

        corpo_valido = processar_pose(self.landmarker, self.mostrar_marcacoes, imagem_np, timestamp, frame,
                                      self.sessao, exibir_resultado=True)

        self._tocar_sons(corpo_valido, repeticoes_antes)

        desenhar_texto_centralizado(frame, f"Exercicio: {self.sessao.exercicio.nome}", 0.97)


def calcular_timestamp(ao_vivo, inicio_relogio, indice_do_quadro, fps, ultimo_timestamp):
    """Timestamp em ms, sempre crescente (o MediaPipe no modo VIDEO exige isso)."""

    if ao_vivo:
        timestamp = int((time.monotonic() - inicio_relogio) * 1000)
    else:
        timestamp = int(indice_do_quadro * 1000 / fps)

    return max(timestamp, ultimo_timestamp + 1)


def salvar_resultados(resultados):
    """Grava no banco sem derrubar o programa se o banco falhar (o resumo ainda aparece na tela)."""

    for resultado in resultados:
        try:
            salvar_treino(resultado)
        except Exception:
            logger.exception("Nao foi possivel salvar o treino no banco")


def abrir_gravador(caminho, fps, frame):
    """Cria o arquivo de video de saida (mp4) com o tamanho do quadro."""

    caminho.parent.mkdir(parents=True, exist_ok=True)
    altura, largura, _ = frame.shape

    gravador = cv2.VideoWriter(str(caminho), cv2.VideoWriter_fourcc(*"mp4v"), fps, (largura, altura))

    if not gravador.isOpened():
        raise SystemExit(f"Nao foi possivel criar o video de saida '{caminho}'.")

    return gravador


def executar(fonte="0", exercicio=None, sem_espelho=False, meta=None, arquivo_saida=None, ao_progresso=None, com_som=False):
    """Abre a camera (ou video) e roda o treino. Devolve os resultados dos exercicios feitos (ja salvos no banco).

    Com arquivo_saida, roda sem janela, o mais rapido possivel, e grava o video com os desenhos nesse arquivo.
    ao_progresso(quadros_lidos, total_de_quadros) e chamado a cada quadro nesse modo (total pode ser 0).
    com_som: nesse modo, os sons entram como trilha de audio do video gerado (precisa do ffmpeg).
    """

    cap, ao_vivo = abrir_fonte(fonte)
    total_quadros = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    gravador = None
    configuracoes = obter_configuracoes()
    opcoes_pose, opcoes_gestos = criar_opcoes()

    espelhar = ao_vivo and not sem_espelho
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    inicio_relogio = time.monotonic()
    ultimo_timestamp = -1
    indice_do_quadro = 0
    app = None

    try:
        with mp.tasks.vision.PoseLandmarker.create_from_options(opcoes_pose) as landmarker, \
             mp.tasks.vision.GestureRecognizer.create_from_options(opcoes_gestos) as reconhecedor:

            if arquivo_saida:
                sons = GravadorSons(configuracoes.volume_sons) if com_som else Sons(ativo=False)
            else:
                sons = Sons(ativo=configuracoes.sons_ativos, volume=configuracoes.volume_sons)

            app = App(landmarker, reconhecedor, exercicio, meta, mostrar_dicas=arquivo_saida is None, sons=sons)

            while True:

                # ret e True se o quadro foi lido; frame e a imagem (matriz de pixels BGR)
                ret, frame = cap.read()

                if not ret:
                    if ao_vivo:
                        logger.warning("A camera parou de enviar imagem")
                    break

                if espelhar:
                    frame = cv2.flip(frame, 1)

                imagem_np = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

                timestamp = calcular_timestamp(ao_vivo, inicio_relogio, indice_do_quadro, fps, ultimo_timestamp)
                ultimo_timestamp = timestamp

                app.processar_quadro(frame, imagem_np, timestamp)

                if arquivo_saida:
                    if gravador is None:
                        gravador = abrir_gravador(arquivo_saida, fps, frame)
                    gravador.write(frame)

                    if ao_progresso:
                        ao_progresso(indice_do_quadro + 1, total_quadros)
                else:
                    cv2.imshow("QuadroAtual", frame)

                    if not app.tratar_tecla(cv2.waitKey(1) & 0xFF):
                        break

                indice_do_quadro += 1
    finally:
        cap.release()
        cv2.destroyAllWindows()

        if gravador is not None:
            gravador.release()

            if app is not None and isinstance(app.sons, GravadorSons):
                adicionar_audio_ao_video(arquivo_saida, app.sons.eventos, indice_do_quadro / fps, configuracoes.volume_sons)

        if app is not None:
            app.finalizar_sessao()
            salvar_resultados(app.resultados)

    return app.resultados if app else []
