import itertools
import re
from typing import Iterator

class MaskEngine:

    def __init__(self, masks: list[str], variables: dict[str, list[str]]):
        self.masks = masks
        
        self._pattern = re.compile(r"\{(\w+)\}")        
        self.variables = self._expand_case_mutations(variables)

    def _expand_case_mutations(self, variables_dict: dict[str, list[str]]) -> dict[str, list[str]]:
        expanded = {}
        for key, words in variables_dict.items():
            mutated_list = []
            for word in words:
                lower_word = word.lower()
                cap_word = word.capitalize()
                
                if lower_word not in mutated_list:
                    mutated_list.append(lower_word)
                if cap_word not in mutated_list:
                    mutated_list.append(cap_word)
            expanded[key] = mutated_list
        return expanded

    def generate(self) -> Iterator[str]:
        for mask in self.masks:
            keys_needed = self._pattern.findall(mask)
            
            if not keys_needed:
                yield mask
                continue
                
            lists_to_product = []

            for key in keys_needed:
                if key not in self.variables:
                    raise ValueError(f"[!] A máscara '{mask}' exige uma chave '{{{key}}}', mas nenhum dado/wordlist foi repassado via '--var {key}=...'")
                
                lists_to_product.append(self.variables[key])
                
            for combination in itertools.product(*lists_to_product):
                mapping = dict(zip(keys_needed, combination))
                word = mask.format(**mapping)
                yield word
