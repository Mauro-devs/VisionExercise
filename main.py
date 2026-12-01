# Execução (a partir da raiz do projeto):
#   uv run python main.py                                          (menu: treino livre, modo meta e histórico)
#   uv run python main.py --sem-cli                                (pula o menu: só abre a câmera, com o desempenho no vídeo)
#   uv run python main.py --fonte 1                                (outra webcam)
#   uv run python main.py --fonte videos/AgachamentoVideo.mp4 --exercicio agachamento
#   uv run python main.py historico                                (treinos anteriores e evolução da consistência)
# Uso: faça o gesto para escolher o exercício (1 dedo = agachamento, 2 dedos = flexão), afaste-se e comece.
# Teclas: B troca o exercício, A mostra/esconde esqueleto e ângulo, Q sai (a janela do vídeo precisa estar em foco).
# Modelos: Pose Landmarker (lite) e Gesture Recognizer, do Google MediaPipe, baixados na primeira execução.
from src.cli import app

if __name__ == "__main__":
    app()
