# As peças do comercial feito com a foto do anúncio: de onde vêm e a licença

Usado por `recorte_da_foto.py`.

| Arquivo | O que é | Origem | Licença |
|---|---|---|---|
| `nitidez.onnx` | a rede pequena que deixa a foto do anúncio mais nítida | o modelo `realesr-general-x4v3` do Real-ESRGAN (xinntao/Real-ESRGAN), passado para o formato ONNX, sem mudar os pesos | BSD 3-Clause, abaixo |
| (não vem no repositório) `isnet-general-use.onnx` | a rede que recorta o produto do fundo | o modelo ISNet do DIS (xuebinqin/DIS), pelo rembg (danielgatis/rembg), que o servidor baixa uma vez | Apache License 2.0 (DIS) e MIT (rembg) |

A parede, a bancada, as sombras e a luz são desenhadas pelo nosso código (`desenho_do_comercial.py`), sem imagem de ninguém.

## Real-ESRGAN: BSD 3-Clause License

Copyright (c) 2021, Xintao Wang
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following
conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
   disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived
   from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT
NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR
OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
