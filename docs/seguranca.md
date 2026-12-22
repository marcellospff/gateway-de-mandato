# Segurança da demo pública

A demo pública é um site aberto a qualquer pessoa. Este documento lista o que ela protege, como e o que fica de fora. O objetivo principal é que **nenhum visitante consiga mudar o site, a API ou o que outro visitante vê**.

## O que está exposto

Só a API pública da demo (`gateway_mandato.publico`), sob `/api`:

| Rota | O que faz |
|---|---|
| `GET /api/saude` | Diz se a API está de pé |
| `GET /api/demo/cenas` | Lista as cenas |
| `GET /api/demo/cenas/{id}` | Roda a cena com o mandato de referência |
| `POST /api/demo/cenas/{id}` | Roda a cena com o mandato montado no editor |
| `GET /api/demo/mandato` | Mandato de referência, ponto de partida do editor |
| `POST /api/demo/laboratorio` | Roda o laboratório com o texto do visitante |
| `GET /api/demo/metricas` | Métricas da suíte de ataques por combinação de camadas |

As rotas que gravam no gateway (`/pessoas`, `/mandatos`, `/tarefas`, `/pedidos`, `/trilha`) existem só no app de uso local (`gateway_mandato.api`) e **não são publicadas**. A entrada da função na Vercel (`servidor/main.py`) importa apenas o app público. Um teste garante que essas rotas respondem 404 no app público.

## Proteções e o que cada uma não cobre

**1. Sem estado.** Cada requisição monta um mundo simulado novo na memória, roda a história inteira e devolve o resultado. Nada é gravado: não há banco, arquivo nem sessão.
- *Protege:* um visitante não altera nada que outro veja; não há dado de visitante para vazar.
- *Não cobre:* nada a acrescentar; é a proteção mais forte da lista, porque elimina o alvo.

**2. Só leitura e métodos restritos.** As rotas aceitam só `GET` e `POST`; `PUT`, `PATCH` e `DELETE` respondem 405. Os `POST` só calculam, não gravam.

**3. Entradas validadas.**
- Corpo da requisição limitado a 16 KB, conferido pelo cabeçalho e também contando os bytes durante a leitura (o cabeçalho pode faltar ou mentir). Acima disso, 413.
- Texto do laboratório entre 1 e 1.000 caracteres.
- Ajustes do mandato em faixas fechadas (por exemplo, até R$ 5.000 por compra), com duas casas decimais e categorias de uma lista fixa.
- Nenhum campo extra é aceito.
- *Não cobre:* um texto válido e malicioso. Por isso o item 6.

**4. Cabeçalhos de segurança em toda resposta da API.** `X-Content-Type-Options: nosniff` (o navegador não tenta adivinhar que JSON é HTML), `X-Frame-Options: DENY` e `frame-ancestors 'none'` (a API não pode ser embutida em outro site), `Content-Security-Policy: default-src 'none'` (uma resposta da API aberta direto no navegador não carrega nada), `Referrer-Policy: no-referrer` e `Cache-Control: no-store` nas respostas que dependem do visitante.

**5. Erros sem detalhes.** Um erro inesperado responde `{"detail": "erro interno"}`, sem rastro de pilha nem nomes internos. A documentação interativa (`/docs`) fica desligada, porque carregaria scripts de fora do site.

**6. Texto do visitante tratado como dado.** O texto do laboratório volta dentro do JSON e o site o exibe como texto (React escapa por padrão; o site não usa `dangerouslySetInnerHTML`). A política de conteúdo do site (CSP) impede scripts que não sejam do próprio site.
- *Não cobre:* um erro futuro no site que injete HTML cru. A CSP é a segunda barreira para esse caso.

**7. Cache na CDN para o que é igual para todos.** As rotas `GET` são determinísticas e saem com `s-maxage=86400`. A CDN da Vercel responde sem acordar a função, o que reduz custo e o efeito de abuso.

**8. Limite de requisições no firewall da Vercel.** Uma regra de rate limit por IP em `/api/` (no plano Hobby, uma regra de janela fixa). Um contador dentro da função não funcionaria: cada instância tem a sua memória.
- *Não cobre:* muitos IPs diferentes ao mesmo tempo (ataque distribuído). A Vercel tem mitigação de DDoS automática em todos os planos; o resto é aceito como risco de uma demo gratuita.

**9. Tempo máximo por execução.** A função tem `maxDuration` curto. Uma cena roda em milissegundos.

**10. Nenhum segredo.** A demo não usa chave de API, token nem variável secreta. As chaves Ed25519 da Marina, do agente e do gateway são **públicas de propósito**: saem de sementes fixas no código para a demo ser reproduzível, e só assinam trilhas simuladas. Elas não protegem nada real e não devem ser usadas fora da demo.

**11. Dependências travadas.** `uv.lock` e `package-lock.json` fixam versões exatas; o CI instala com `--locked` / `npm ci`.
- *Não cobre:* uma falha descoberta depois numa versão travada. O Dependabot avisa quando houver atualização de segurança.

**12. Política de conteúdo do site (CSP) com nonce.** A cada página, o site sorteia um número (nonce) e só roda scripts que o carregam; tudo vem do próprio domínio (`default-src 'self'`), as fontes são servidas pelo site (sem Google Fonts nem CDN de terceiros) e o site só conversa com a própria origem (`connect-src 'self'`). Também saem `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `nosniff`, `Cross-Origin-Opener-Policy` e `Permissions-Policy` sem câmera, microfone ou localização.
- *Protege:* um texto que chegasse à página como HTML não executaria script, e o site não pode ser embutido em outro para enganar cliques.
- *Não cobre:* atributos `style="..."` são permitidos, porque as animações os usam; eles não executam código. O nonce obriga as páginas a serem geradas a cada visita, um custo pequeno aceito em troca.

**13. O site confere o que recebe.** Toda resposta da API passa por esquemas (zod) antes de ir para a tela; formato inesperado vira mensagem de erro, não tela quebrada. O cliente só chama `/api` na mesma origem, sem cookies, e com tempo máximo de 15 s. Exemplos reais da API ficam no repositório e um teste quebra se a API e o site saírem de sincronia.

## O que não é protegido (e por quê)

- **Ninguém faz login.** Não há conta, então não há senha para roubar; também não há como limitar por pessoa, só por IP.
- **A demo não é o produto.** Ela roda um mundo simulado. Nenhum dinheiro, nenhuma chave Pix real e nenhum dado pessoal real passam por ela.
- **O site em si** (HTML, JavaScript, imagens) sai do código do repositório; as páginas são montadas a cada visita só por causa do nonce, sem dado de visitante. Só quem tem permissão de escrita no GitHub muda o que é publicado.

## Configuração na Vercel (feita no painel, fora do código)

1. **Firewall > Rate limit:** uma regra para caminho começando com `/api/`, janela de 60 s, limite de 60 requisições por IP, ação 429.
2. **Deployment Protection:** prévias de PR protegidas (padrão da Vercel), produção aberta.
3. **GitHub:** proteção da branch `main` (merge só por PR, CI verde obrigatório).
