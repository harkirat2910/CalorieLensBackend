from __future__ import annotations
from pathlib import Path
from typing import List, Tuple, Dict

import torch
from PIL import Image
import json

# CLIP (open-source)
import open_clip  # pip install open_clip_torch

# We’ll load ingredients from app/data/ingredients.json
DATA_DIR = Path(__file__).resolve().parent / "data"
INGR_PATH = DATA_DIR / "ingredients.json"

# Simple text prompt template
def _promptize(ingredient: str) -> str:
    # You can try multiple templates and average if you want more robustness.
    return f"a food photo containing {ingredient}"

class IngredientTagger:
    """
    Zero-shot multi-label ingredient recognizer using CLIP (ViT-B/32).
    - Loads a list of ingredient names (strings).
    - Computes cosine similarities between the image and each ingredient prompt.
    - Returns top matches above a threshold, as (ingredient, score in [0,1]).
    """
    def __init__(self, model_name: str = "ViT-B-32", pretrained: str = "openai", device: str | None = None):
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_name, pretrained=pretrained, device=self.device
        )
        self.tokenizer = open_clip.get_tokenizer(model_name)
        self.model.eval()

        # Load ingredient vocabulary
        if not INGR_PATH.exists():
            raise FileNotFoundError(f"ingredients.json not found at: {INGR_PATH}")
        self.ingredients: List[str] = json.loads(INGR_PATH.read_text())

        # Precompute text embeddings for all ingredients (one-time)
        prompts = [_promptize(i) for i in self.ingredients]
        with torch.inference_mode():
            text_tokens = self.tokenizer(prompts).to(self.device)
            text_features = self.model.encode_text(text_tokens)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
        self.text_features = text_features  # [N_ingr, D]

    @torch.inference_mode()
    def predict(self, image_path: str, topk: int = 8, threshold: float = 0.24) -> List[Tuple[str, float]]:
        """
        Returns a list of (ingredient_name, score [0..1]) sorted by confidence desc.
        threshold: similarity threshold for multi-label selection.
        """
        img = Image.open(image_path).convert("RGB")
        image = self.preprocess(img).unsqueeze(0).to(self.device)
        image_features = self.model.encode_image(image)
        image_features = image_features / image_features.norm(dim=-1, keepdim=True)  # [1, D]

        # Cosine similarity in [-1, 1] -> convert to [0,1]
        sims = (image_features @ self.text_features.T).squeeze(0)  # [N_ingr]
        sims = sims.clamp(min=-1.0, max=1.0)
        scores = (sims + 1.0) * 0.5  # map to [0,1]

        # Pick all above threshold, limited by topk
        top_idx = torch.argsort(scores, descending=True).tolist()
        results: List[Tuple[str, float]] = []
        for idx in top_idx:
            s = float(scores[idx].item())
            if s < threshold and len(results) > 0:
                # after we collected something and fell below threshold, stop early
                break
            results.append((self.ingredients[idx], s))
            if len(results) >= topk:
                break
        # Ensure at least one is returned
        if not results:
            # Return the best guess even if below threshold
            best = int(torch.argmax(scores).item())
            results = [(self.ingredients[best], float(scores[best].item()))]
        return results
