# SM6 Planejamento e Gestão — site

Site institucional bilíngue (PT-BR / EN), estático, gerado por um script Python sem dependências.

```bash
python3 v3/build.py            # gera v3/dist e verifica HTML e âncoras
python3 v3/build.py --og       # também regenera as imagens de compartilhamento (Chromium)
```

- Conteúdo: `v3/content/` (`pt.json`, `en.json`, `site.json`)
- Layout: `v3/build.py` e `v3/src/style.css`
- Publicação: GitHub Actions (`.github/workflows/pages.yml`) gera `v3/dist` e publica no GitHub Pages a cada push no `main`.

Versões anteriores: marcações `v1` e `v2` (branch `v2-boutique`).

Fontes Inter e Newsreader sob a SIL Open Font License (`v3/src/fonts/OFL.txt`).
