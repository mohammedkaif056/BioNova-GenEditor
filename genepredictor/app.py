from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
import torch
import os
import random
import numpy as np
from transformers import AutoModel, AutoTokenizer, AutoConfig
from pydantic import BaseModel
from datetime import datetime
from contextlib import asynccontextmanager

# Force CPU usage and prevent reloading
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["USE_TORCH"] = "1"
os.environ["USE_CUDA"] = "0"
os.environ["USE_TRITON"] = "0"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["PYTHONPATH"] = os.path.dirname(os.path.abspath(__file__))

# Constants
MODEL_NAME = "zhihan1996/DNABERT-2-117M"
BASES = ['A', 'T', 'C', 'G']
device = "cpu"
torch.set_num_threads(4)  # Adjust based on your CPU cores

# Initialize global vars
tokenizer = None
model = None
REFERENCE_EMBEDDINGS = None

# Reference sequences
REFERENCE_SEQUENCES = [
    "CTACTTCAAATGGGGCTACA",
    "AGTCGTACTGCATGCTCGTA",
    "ATCGCTGACAATGCTGGACA"
]

def initialize_model():
    global tokenizer, model, REFERENCE_EMBEDDINGS
    
    if tokenizer is None:
        print("Loading tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
    
    if model is None:
        print("Loading model...")
        config = AutoConfig.from_pretrained(MODEL_NAME, trust_remote_code=True)
        model = AutoModel.from_pretrained(MODEL_NAME, config=config, trust_remote_code=True)
        model.eval()
        for param in model.parameters():
            param.requires_grad = False
        print("Model loaded successfully!")
    
    if REFERENCE_EMBEDDINGS is None:
        print("Generating reference embeddings...")
        REFERENCE_EMBEDDINGS = generate_reference_token_embedding(REFERENCE_SEQUENCES)
        print("Reference embeddings ready!")

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_model()
    yield

app = FastAPI(lifespan=lifespan)

# Add CORS middleware to allow requests from any origin (React Native, browser, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

def set_seed(seed=42):
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

set_seed()

# Helper functions

def get_token_embeddings(sequence):
    if not all(c in BASES for c in sequence):
        raise ValueError("Sequence must contain only A, T, C, G")
        
    inputs = tokenizer(sequence, return_tensors="pt", truncation=True, padding=True, max_length=512)
    with torch.no_grad():
        outputs = model(**inputs)
    if isinstance(outputs, tuple):
        hidden_states = outputs[0]
    elif hasattr(outputs, 'last_hidden_state'):
        hidden_states = outputs.last_hidden_state
    else:
        hidden_states = outputs
    return hidden_states.squeeze(0)

def generate_reference_token_embedding(sequences):
    all_token_embeds = []
    max_len = 0
    for seq in sequences:
        token_embed = get_token_embeddings(seq)
        all_token_embeds.append(token_embed)
        max_len = max(max_len, token_embed.size(0))

    padded_embeds = []
    for emb in all_token_embeds:
        pad_size = max_len - emb.size(0)
        if pad_size > 0:
            emb = torch.cat([emb, torch.zeros(pad_size, emb.size(1), device=device)], dim=0)
        padded_embeds.append(emb)

    return torch.stack(padded_embeds).mean(dim=0)

def find_problematic_position(token_embeddings, reference_embeddings):
    cos = torch.nn.CosineSimilarity(dim=1)
    similarities = cos(token_embeddings, reference_embeddings[:token_embeddings.size(0)])
    return torch.argmin(similarities).item()

def choose_best_alternate_base(seq, idx, reference_token_embeddings):
    best_base = None
    best_score = -1
    original_base = seq[idx]

    for base in [b for b in BASES if b != original_base]:
        new_seq = seq[:idx] + base + seq[idx + 1:]
        token_embeds = get_token_embeddings(new_seq)
        sequence_embed = token_embeds.mean(dim=0).unsqueeze(0)
        reference_mean = reference_token_embeddings.mean(dim=0).unsqueeze(0)
        score = torch.cosine_similarity(sequence_embed, reference_mean).item()
        if score > best_score:
            best_score = score
            best_base = base

    return best_base, best_score

def get_sequence_score(seq, reference_token_embeddings):
    token_embeds = get_token_embeddings(seq)
    sequence_embed = token_embeds.mean(dim=0).unsqueeze(0)
    reference_mean = reference_token_embeddings.mean(dim=0).unsqueeze(0)
    return torch.cosine_similarity(sequence_embed, reference_mean).item()

def predict_edit(seq, reference_token_embeddings):
    token_embeds = get_token_embeddings(seq)
    problem_idx = find_problematic_position(token_embeds, reference_token_embeddings)
    new_base, edited_score = choose_best_alternate_base(seq, problem_idx, reference_token_embeddings)
    edited_seq = seq[:problem_idx] + new_base + seq[problem_idx + 1:]
    return edited_seq, problem_idx, new_base, edited_score

# Request model
class DNASequence(BaseModel):
    sequence: str

# GET handler to avoid 405 errors on browser visits
@app.get("/predict")
async def predict_get_info():
    return PlainTextResponse(
        "Please use POST /predict with JSON payload {'sequence': 'ATGCGTACGTAGCTAGCTAG'}"
    )

@app.post("/predict")
async def predict_sequence(data: DNASequence):
    try:
        sequence = data.sequence.upper()
        
        # Validate input length
        if len(sequence) != 20:
            return JSONResponse(
                status_code=400,
                content={"error": "Sequence must be exactly 20 characters long"}
            )
        
        if not all(c in BASES for c in sequence):
            return JSONResponse(
                status_code=400,
                content={"error": "Sequence must contain only A, T, C, G"}
            )

        original_score = get_sequence_score(sequence, REFERENCE_EMBEDDINGS)
        edited_seq, index, base, edited_score = predict_edit(sequence, REFERENCE_EMBEDDINGS)
        
        efficiency = int(edited_score * 100)
        original_efficiency = int(original_score * 100)
        
        change_indicator = '.' * 20
        if index < len(change_indicator):
            change_indicator = change_indicator[:index] + '*' + change_indicator[index+1:]

        if edited_score > original_score:
            message = f"🔼 Editing improves similarity from {original_efficiency}% to {efficiency}%"
        else:
            message = f"✅ Sequence is already optimal (similarity: {original_efficiency}%)"

        return {
            "originalSequence": sequence,
            "editedSequence": edited_seq,
            "changeIndicator": change_indicator,
            "efficiency": efficiency,
            "changedPosition": index + 1,
            "originalBase": sequence[index],
            "newBase": base,
            "message": message,
            "originalEfficiency": original_efficiency
        }
    except Exception as e:
        print(f"Error in prediction: {str(e)}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=4000, reload=False)



# import threading
# from serial_reader import read_serial_data

# sensor_data = {"temperature": None}

# def serial_background_reader():
#     while True:
#         try:
#             value = read_serial_data()
#             sensor_data["temperature"] = value
#         except Exception as e:
#             print("Error reading sensor:", e)

# @app.on_event("startup")
# def start_serial_thread():
#     thread = threading.Thread(target=serial_background_reader, daemon=True)
#     thread.start()