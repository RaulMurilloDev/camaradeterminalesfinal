import cv2
import glob
import os
import platform
import re

class CameraService:
    def __init__(self):
        self.cap = None
        self.index = None
        self.system = platform.system()  # Detecta el sistema operativo
        try:
            cv2.utils.logging.setLogLevel(cv2.utils.logging.ERROR)
        except Exception:
            pass

    def find_cameras(self):
        """Retorna una lista de índices de cámaras disponibles"""
        cameras = []
        
        # Diferentes métodos según el sistema operativo
        if self.system == "Windows":
            # Windows - probar con DSHOW
            for i in range(5):
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if cap.isOpened():
                    cameras.append(i)
                    cap.release()
                else:
                    # Intentar con MSMF si DSHOW falla
                    cap = cv2.VideoCapture(i, cv2.CAP_MSMF)
                    if cap.isOpened():
                        cameras.append(i)
                        cap.release()
        
        elif self.system == "Linux":
            # Linux/Raspberry Pi - probar dispositivos /dev/video*.
            # Filtrar por nombre para evitar nodos de salida/configuración que no son capturables.
            video_devices = sorted(
                glob.glob('/dev/video*'),
                key=lambda p: int(re.search(r'(\d+)$', p).group(1)) if re.search(r'(\d+)$', p) else float('inf')
            )

            def is_valid_video_node(path):
                name_file = os.path.join('/sys/class/video4linux', os.path.basename(path), 'name')
                if not os.path.exists(name_file):
                    return True
                try:
                    with open(name_file, 'r', encoding='utf-8') as f:
                        name = f.read().strip().lower()
                    invalid_keywords = ['output', 'config', 'stitch', 'tdn', 'pispbe', 'decoder', 'encoder']
                    if any(keyword in name for keyword in invalid_keywords):
                        return False
                except Exception:
                    pass
                return True

            for dev_path in video_devices:
                if not os.path.exists(dev_path) or not is_valid_video_node(dev_path):
                    continue

                cap = cv2.VideoCapture(dev_path)
                if cap.isOpened():
                    cameras.append(dev_path)
                if cap:
                    cap.release()

            # Si no se detectan dispositivos por nombre, probar índices numéricos.
            if not cameras:
                for i in range(5):
                    for api in [cv2.CAP_V4L2, cv2.CAP_ANY]:
                        cap = cv2.VideoCapture(i, api)
                        if cap.isOpened():
                            cameras.append(i)
                            cap.release()
                            break
                        if cap:
                            cap.release()
                    if cameras:
                        break
        
        elif self.system == "Darwin":  # macOS
            for i in range(5):
                cap = cv2.VideoCapture(i)
                if cap.isOpened():
                    cameras.append(i)
                    cap.release()
        
        return cameras

    def start(self, camera_id):
        """Inicia la cámara seleccionada"""
        self.stop()  # Detener cualquier cámara previa
        
        print(f"🔧 Intentando iniciar cámara: {camera_id} en {self.system}")
        
        if self.system == "Windows":
            # Intentar con DSHOW primero, luego MSMF
            for api in [cv2.CAP_DSHOW, cv2.CAP_MSMF]:
                self.cap = cv2.VideoCapture(camera_id, api)
                if self.cap.isOpened():
                    print(f"✅ Cámara {camera_id} iniciada con {api}")
                    self.index = camera_id
                    # Configurar propiedades básicas
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                    self.cap.set(cv2.CAP_PROP_FPS, 30)
                    return True
                if self.cap:
                    self.cap.release()
        
        elif self.system == "Linux":
            # Si camera_id es un string como "/dev/video0", usarlo directamente
            if isinstance(camera_id, str) and camera_id.startswith("/dev/video"):
                self.cap = cv2.VideoCapture(camera_id, cv2.CAP_V4L2)
            else:
                # Probar diferentes APIs para Linux
                for api in [cv2.CAP_V4L2, cv2.CAP_ANY]:
                    self.cap = cv2.VideoCapture(camera_id, api)
                    if self.cap.isOpened():
                        break
            
            if self.cap and self.cap.isOpened():
                print(f"✅ Cámara {camera_id} iniciada en Linux")
                self.index = camera_id
                # Configurar propiedades para Raspberry Pi
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                self.cap.set(cv2.CAP_PROP_FPS, 30)
                # Añadir buffers para mejor rendimiento
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                return True
        
        elif self.system == "Darwin":  # macOS
            self.cap = cv2.VideoCapture(camera_id)
            if self.cap.isOpened():
                print(f" Cámara {camera_id} iniciada en macOS")
                self.index = camera_id
                return True
        
        # Si llegamos aquí, falló
        if self.cap:
            self.cap.release()
            self.cap = None
        print(f" No se pudo iniciar la cámara {camera_id}")
        return False

    def get_frame(self):
        """Obtiene un frame de la cámara"""
        if not self.cap:
            return None
        
        # Leer frame
        ret, frame = self.cap.read()
        
        if not ret:
            print("No se pudo leer frame, reintentando...")
            # Intentar reconectar
            self.cap.release()
            if self.index is not None:
                self.start(self.index)
                ret, frame = self.cap.read() if self.cap else (False, None)
        
        return frame if ret else None

    def stop(self):
        """Detiene la cámara"""
        if self.cap:
            self.cap.release()
            self.cap = None
        self.index = None

    def get_camera_info(self):
        """Obtiene información de la cámara actual"""
        if not self.cap:
            return {}
        
        info = {
            "width": int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": int(self.cap.get(cv2.CAP_PROP_FPS)),
            "index": self.index,
            "system": self.system
        }
        return info