"""El motor de IA: LTX-2.5 (código abierto) en una tarjeta gráfica rentada por segundo en Modal.

Recibe de cada toma su primera y su última foto (las dibuja Blender) y el pedazo de voz que se oye en ella.
Regresa el movimiento entre las dos fotos, con la boca siguiendo esa voz. La voz del video nunca cambia: aquí solo se escucha.

Uso:  modal run -q fabrica/ltx_modal.py --pedido ia/pedido.json
El pedido lo escribe motor_ia.py. Corre siempre con -q: Modal imprime el nombre de la cuenta y este repositorio es público."""
import json
import sys
import time
from pathlib import Path

import modal

MODELO = "/pesos/modelo"                  # los pesos ya viven en este disco de Modal; no se vuelven a bajar
app = modal.App("fabrica-ltx")
volumen = modal.Volume.from_name("ltx-2-5")
imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("torch", "torchvision", "torchaudio", "diffusers==0.43.0", "huggingface_hub>=1.32.0,<2.0", "transformers==5.15.0",
                 "accelerate", "safetensors", "sentencepiece", "protobuf", "av", "Pillow", "numpy", "scipy")
)


@app.cls(image=imagen, gpu="RTX-PRO-6000", volumes={"/pesos": volumen}, timeout=240, startup_timeout=600, scaledown_window=20, max_containers=1, retries=0)
class Animador:
    @modal.enter()
    def cargar(self):
        import torch
        from diffusers import LTX2LatentUpsamplePipeline, LTX2Pipeline
        from diffusers.pipelines.ltx2.latent_upsampler import LTX2LatentUpsamplerModel
        from diffusers.pipelines.ltx2.pipeline_ltx2_condition import LTX2ConditionPipeline

        t = time.time()

        class EntreFotos(LTX2ConditionPipeline):
            """La última foto va en el cuadro exacto en que acaba la toma; de fábrica caería hasta 8 cuadros antes."""
            cuadro_final = None

            def _prepare_keyframe_coords(self, *args, **kw):
                if self.cuadro_final is not None:
                    kw["pixel_frame_idx"] = self.cuadro_final
                return super()._prepare_keyframe_coords(*args, **kw)

        base = LTX2Pipeline.from_pretrained(MODELO, dtype=torch.bfloat16)
        ampliador = LTX2LatentUpsamplerModel.from_pretrained(MODELO, subfolder="latent_upsampler", dtype=torch.bfloat16)
        base.to("cuda")
        ampliador.to("cuda")
        base.vae.enable_tiling()
        self.ampliar = LTX2LatentUpsamplePipeline(vae=base.vae, latent_upsampler=ampliador)
        self.tubo = EntreFotos(**{k: getattr(base, k, None) for k in (
            "scheduler", "vae", "audio_vae", "text_encoder", "tokenizer", "connectors", "transformer", "vocoder", "processor", "prompt_enhancer", "duration_head")})
        self.voz = None
        base.transformer.register_forward_pre_hook(self._voz_fija, with_kwargs=True)
        self.carga = time.time() - t

    def _voz_fija(self, _, args, kw):
        """En cada paso el modelo oye la voz grabada, limpia, en vez del sonido que él iba inventando."""
        import torch

        if self.voz is not None:
            v = self.voz.to(kw["audio_hidden_states"])
            if v.shape != kw["audio_hidden_states"].shape:
                raise ValueError(f"la voz mide {tuple(v.shape)} y el modelo espera {tuple(kw['audio_hidden_states'].shape)}")
            kw["audio_hidden_states"] = v
            kw["audio_timestep"], kw["audio_sigma"] = torch.zeros_like(kw["audio_timestep"]), torch.zeros_like(kw["audio_sigma"])
        return args, kw

    def _codificar(self, wav, segundos):
        """La voz como la entiende el modelo: su espectro, pasado por el codificador de sonido de LTX."""
        import io

        import torch
        import torchaudio
        from scipy.io import wavfile

        vae, c = self.tubo.audio_vae, self.tubo.audio_vae.config
        hz, x = wavfile.read(io.BytesIO(wav))
        x = torch.from_numpy(x.astype("float32") / 32768.0).reshape(1, -1)
        if hz != c.sample_rate:
            x = torchaudio.functional.resample(x, hz, c.sample_rate)
        largo = round(segundos * c.sample_rate / c.mel_hop_length / vae.temporal_compression_ratio)
        falta = (largo + 2) * vae.temporal_compression_ratio * c.mel_hop_length - x.shape[-1]
        x = torch.nn.functional.pad(x, (0, max(0, falta))).repeat(c.in_channels, 1)[None]
        n_fft = getattr(c, "n_fft", None) or 1024
        mel = torchaudio.transforms.MelSpectrogram(sample_rate=c.sample_rate, n_fft=n_fft, win_length=n_fft, hop_length=c.mel_hop_length, f_min=0.0, f_max=c.sample_rate / 2,
                                                   n_mels=c.mel_bins, window_fn=torch.hann_window, center=True, pad_mode="reflect", power=1.0, mel_scale="slaney", norm="slaney")
        m = torch.log(mel(x).clamp(min=1e-5)).permute(0, 1, 3, 2)
        z = vae.encode(m.to(vae.device, vae.dtype)).latent_dist.mode()[:, :, :largo]
        z = z.transpose(1, 2).flatten(2, 3).float()
        return (z - vae.latents_mean.to(z)) / vae.latents_std.to(z)

    @modal.method()
    def animar(self, primera, ultima, voz, texto, cuadros, fps, semilla, ancho, alto):
        """Dos etapas: mitad de tamaño (8 pasos), ampliar al doble y afinar (3 pasos). Regresa el clip y los segundos de tarjeta."""
        import io
        import subprocess

        import numpy as np
        import torch
        from diffusers.pipelines.ltx2.pipeline_ltx2_condition import LTX2VideoCondition
        from diffusers.pipelines.ltx2.utils import DISTILLED_SIGMA_VALUES, STAGE_2_DISTILLED_SIGMA_VALUES
        from PIL import Image, ImageOps

        t = time.time()
        total = max(9, -(-(cuadros - 1) // 8) * 8 + 1)            # el modelo solo hace 8n + 1 cuadros; sobran unos y se cortan
        W, H = -(-ancho // 64) * 64, -(-alto // 64) * 64          # y medidas múltiplos de 64: se le pone una orilla y al final se quita
        ox, oy = (W - ancho) // 2, (H - alto) // 2

        def foto(b):
            a = np.asarray(ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (ancho, alto)))
            return Image.fromarray(np.pad(a, ((oy, H - alto - oy), (ox, W - ancho - ox), (0, 0)), mode="edge"))

        self.tubo.cuadro_final = cuadros - 1
        self.voz = self._codificar(voz, total / fps)
        comun = dict(
            conditions=[LTX2VideoCondition(frames=foto(primera), index=0, strength=1.0), LTX2VideoCondition(frames=foto(ultima), index=-1, strength=1.0)],
            prompt=texto, num_frames=total, frame_rate=float(fps),
            # el modelo destilado se usa sin guía; los valores de fábrica lo empeoran
            guidance_scale=1.0, audio_guidance_scale=1.0, stg_scale=0.0, audio_stg_scale=0.0, modality_scale=1.0, audio_modality_scale=1.0,
            guidance_rescale=0.0, audio_guidance_rescale=0.0, spatio_temporal_guidance_blocks=None,
            generator=torch.Generator("cuda").manual_seed(semilla), return_dict=False,
        )
        try:
            chico, sonido = self.tubo(height=H // 2, width=W // 2, sigmas=DISTILLED_SIGMA_VALUES, output_type="latent", **comun)
            grande = self.ampliar(latents=chico, output_type="latent", return_dict=False)[0]
            video = self.tubo(height=H, width=W, sigmas=STAGE_2_DISTILLED_SIGMA_VALUES, latents=grande, audio_latents=sonido,
                              noise_scale=STAGE_2_DISTILLED_SIGMA_VALUES[0], output_type="np", **comun)[0][0]
        finally:
            self.voz = None
        q = (np.clip(video[:cuadros, oy:oy + alto, ox:ox + ancho], 0, 1) * 255 + 0.5).astype("uint8")
        orden = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ancho}x{alto}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "12",
                 "-preset", "fast", "-pix_fmt", "yuv444p", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "/tmp/clip.mp4"]
        subprocess.run(orden, input=q.tobytes(), check=True)
        carga, self.carga = self.carga, 0.0                      # el arranque se cobra una sola vez, en el primer clip
        return Path("/tmp/clip.mp4").read_bytes(), time.time() - t, carga


@app.local_entrypoint()
def main(pedido: str):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fabrica import motor_ia

    ruta = Path(pedido)
    motor = Animador()

    def animar(x, semilla, p):
        leer = lambda n: (ruta.parent / n).read_bytes()
        return motor.animar.remote(leer(x["fotos"][0]), leer(x["fotos"][1]), leer(x["voz"]), x["texto"], x["cuadros"][1] - x["cuadros"][0] + 1,
                                   p["fps"], semilla, p["ancho"], p["alto"])

    motor_ia.producir(json.loads(ruta.read_text(encoding="utf-8")), ruta.parent, animar)
