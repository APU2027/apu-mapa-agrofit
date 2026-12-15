# Central de mensagens APU PREDICT
Código preparado para Cloudflare Workers. Ainda não publicado em workers.dev.

1. Em https://dash.cloudflare.com/ crie/accesse sua conta. Em Workers & Pages, importe este repositório GitHub e selecione main, diretório raiz `central-web`, nome apu-mensagens, comando de deploy `npx wrangler deploy`.
2. Crie um token GitHub fine-grained em https://github.com/settings/personal-access-tokens/new com acesso apenas ao repositório apu-mapa-agrofit e permissão Contents: Read and write. Defina validade e guarde com segurança. Não publique nem envie o token em chat.
3. Nos ajustes do Worker, adicione os segredos GITHUB_TOKEN e APU_ACCESS_CODE (código aleatório forte, pelo menos 16 caracteres; recomendado 24 ou mais). Não use PIN curto. Nunca use variáveis públicas para segredos.
4. Confirme o binding APU_LIMIT configurado em wrangler.toml. O Worker recusa publicação se faltar qualquer segredo ou binding. O limite de 5 tentativas por minuto por IP é local ao datacenter e não é proteção absoluta.
5. Faça deploy e abra o endereço workers.dev exibido no painel. Teste recado não confidencial e opção apagar. Verifique data/mensagem.json. O arquivo de mensagens é público, e apagar não remove o histórico do GitHub.
6. Para aparecer no display, instale firmware compatível com schema 1. Este commit não altera o firmware. Envio ao GitHub não é confirmação de leitura no aparelho. Não use para emergências ou controle de máquinas.
