"""A LoRA's card: its thumbnail and the prompt that makes it look good.

A LoRA you trained has no model page, so it had no picture, and the only prompt help was its training tags.
Those say what a LoRA knows, not what to type: the concept tags alone can come out with the wrong colours and
a random framing. A card holds what was found to work:

  {id, file, title, prompt, negative, strength, mature, picture, picture_at, updated_at}

`id` is the file's name without its folder and extension, in lower case, so a card belongs to the LoRA on every
instance it is put on (cards are a synced collection, `lora_cards`). `x-ema` uses the card of `x` until it has
one of its own. `picture` is a small WebP as base64: it has to live in the database, because the picture it was
made from goes with the instance. Lists leave it out; /api/lora-cards/picture serves it.
"""
import base64
import io
import re

from .util import now

COLLECTION = "lora_cards"
PICTURE_SIZE = (400, 500)   # the pickers' 4:5
MAX_PROMPT = 4000
EXTENSION = re.compile(r"\.(safetensors|ckpt|pt|sft)$", re.I)
# What every training picture of a rendered or studio dataset shares, and what says how one picture was framed:
# true of the dataset, not of the character.
NOT_STARTER = re.compile(
    r"^(3d|general|sensitive|questionable|explicit|simple background|\w+ background|from (side|behind|above|below)|"
    r"full body|upper body|lower body|cowboy shot|portrait|close-up|head out of frame|profile|straight-on|standing)$", re.I)


def key(name):
    return EXTENSION.sub("", str(name or "").replace("\\", "/").split("/")[-1].strip()).lower()


def find(store, name):
    """The card of a LoRA file, or of the LoRA an -ema file is the average of."""
    k = key(name)
    card = store.get(COLLECTION, k) if k else None
    if card is None and k.endswith("-ema"):
        card = store.get(COLLECTION, k[:-4])
    return card


def public(card):
    """A card as the screens get it: whether it has a picture, not the picture."""
    out = {k: v for k, v in card.items() if k not in ("picture", "v", "mtime")}
    out["picture"] = int(card.get("picture_at") or 0) if card.get("picture") else 0
    return out


def listing(store):
    return {c["id"]: public(c) for c in store.all(COLLECTION)}


def encode_picture(data):
    """Any picture as a small 4:5 WebP in base64, cropped towards the top, where the face is."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(data)) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"That file is not a picture ({exc})")
    img = ImageOps.fit(img, PICTURE_SIZE, Image.LANCZOS, centering=(0.5, 0.15))
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=82)
    return base64.b64encode(buf.getvalue()).decode()


def save(store, name, changes, picture=None):
    """Set the given fields of a LoRA's card (the rest stay), and its picture when `picture` (bytes) is given;
    picture=b'' takes it off. Returns the card."""
    k = key(name)
    if not k:
        raise ValueError("Which LoRA?")
    # an -ema file's first own card starts as a copy of the card it was showing
    card = {"strength": None, "prompt": "", "negative": "", "title": "", "mature": False, **(find(store, name) or {}), "id": k}
    card["file"] = str(name).replace("\\", "/").split("/")[-1]
    for field in ("prompt", "negative", "title"):
        if field in changes:
            text = str(changes[field] or "").strip()
            if len(text) > MAX_PROMPT:
                raise ValueError(f"The {field} is longer than {MAX_PROMPT} characters")
            card[field] = text
    if "strength" in changes:
        raw = changes["strength"]
        if raw in (None, ""):
            card["strength"] = None
        else:
            value = float(raw)
            if not -2 <= value <= 2:  # also refuses NaN
                raise ValueError("The strength goes from -2 to 2")
            card["strength"] = round(value, 3)
    if "mature" in changes:
        card["mature"] = bool(changes["mature"])
    if picture is not None:
        card["picture"] = encode_picture(picture) if picture else ""
        card["picture_at"] = now() if picture else 0
    card["updated_at"] = now()
    return store.put(COLLECTION, card)


def picture(store, name):
    """The card's picture as WebP bytes."""
    card = find(store, name)
    if not card or not card.get("picture"):
        raise FileNotFoundError(f"No picture for {name}")
    return base64.b64decode(card["picture"])


def starter(tags):
    """A first prompt from a LoRA's training tags ([[tag, pictures], ...]), to edit: who and how many, then
    everything seen in 40% of the pictures or more except what only describes the dataset, then a framing."""
    top = max((n for _, n in tags), default=0)
    lead, rest = [], []
    for tag, n in tags:
        if n < 0.4 * top or NOT_STARTER.match(tag):
            continue
        (lead if re.match(r"^(\d\+?(girl|boy)s?|solo)$", tag) else rest).append(tag)
    return ", ".join(dict.fromkeys(lead + rest + ["cowboy shot", "looking at viewer"])) if lead or rest else ""
