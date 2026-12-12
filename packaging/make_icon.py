from PIL import Image
src = Image.open(r"assets\Backgrounds\Manufactoria-icon.png").convert("RGBA")
w, h = src.size
side = max(w, h)
canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
canvas.paste(src, ((side - w) // 2, (side - h) // 2))
canvas.save(r"packaging\manufactoria.ico",
            sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("ico ok", canvas.size)
