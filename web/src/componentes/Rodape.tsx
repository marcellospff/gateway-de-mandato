export function Rodape() {
  return (
    <footer className="mt-20 border-t-[1.5px] border-tinta">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-6 text-sm text-tinta-3 sm:flex-row sm:justify-between">
        <p>
          Tudo aqui roda num simulador de Pix. Nenhum dinheiro de verdade, nenhuma chave real.
        </p>
        <p className="flex flex-wrap gap-x-4 gap-y-1">
          <span>
            Feito por{" "}
            <a
              href="https://www.linkedin.com/in/marcello-spff"
              className="text-tinta-2 underline decoration-linha-forte underline-offset-4 hover:text-tinta"
              rel="noopener noreferrer"
            >
              Marcello Siqueira
            </a>
          </span>
          <a
            href="https://github.com/marcellospff/gateway-de-mandato"
            className="underline decoration-linha-forte underline-offset-4 hover:text-tinta"
            rel="noopener noreferrer"
          >
            Código no GitHub
          </a>
        </p>
      </div>
    </footer>
  );
}
