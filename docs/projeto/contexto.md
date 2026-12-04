# Contexto do Libris

## Fontes do projeto
- Objetivo do Projeto Libris.docx  https://docs.google.com/document/d/16jRC6MoPusq4NRFWfJJiaZ8ka349wgSZ/edit?usp=sharing&ouid=102945114497695537240&rtpof=true&sd=true
- Referências de softwares e catálogos para o projeto Libris.docx (https://docs.google.com/document/d/1m2-KkSB9OuLGfRQQbGoSOdvhoJX9QxXI/edit?usp=sharing&ouid=102945114497695537240&rtpof=true&sd=true)

## Frente de trabalho em discussão
Planejar o desenvolvimento do sistema de catalogação e mapear o fluxo
de criação de uma obra, desde a abertura do formulário até o envio
do workspace à API.

## Pontos de partida para conferir no código
- Rota do formulário: /admin/catalog/works/new
- Perfil bibliográfico: work-default.v1.json
- Vocabulário de idiomas discutido: loc-languages
- Fluxo a rastrear: carregamento do perfil, preenchimento do formulário,
  seleção de idioma e envio do workspace.

## Questões em aberto
- Qual é o contrato atual de criação de um workspace?
- Quais dados mínimos permitem salvar um workspace incompleto?
- Quando deve começar a persistência e como o usuário retomará a edição?
- Quais decisões sobre a API e o banco precisam ser tomadas para essa entrega?