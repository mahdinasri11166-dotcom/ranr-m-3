# Unsloth QLoRA profile — Elf Ranr
# pip install unsloth datasets transformers accelerate trl
from unsloth import FastLanguageModel
from datasets import load_dataset
import torch

max_seq_length = 1024
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name='meta-llama/Meta-Llama-3-8B-Instruct',
    max_seq_length=max_seq_length,
    load_in_4bit=True,
)
model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'],
    bias="none",
    use_gradient_checkpointing=True,
)

def fmt(ex):
    ins = ex.get("instruction") or ""
    out = ex.get("output") or ""
    return {"text": f"### Instruction:\n{ins}\n\n### Response:\n{out}"}

ds = load_dataset("json", data_files='/home/workdir/artifacts/elf-full-win1011/ranr7-main/workspace/finetune/qlora/dataset_20261230_111627.filtered.jsonl', split="train").map(fmt)
# from trl import SFTTrainer; TrainingArguments — complete per Unsloth docs
print("Unsloth QLoRA ready. rows=", len(ds), "max_seq=", max_seq_length)
print("Save adapter then convert to GGUF for the runner.")
