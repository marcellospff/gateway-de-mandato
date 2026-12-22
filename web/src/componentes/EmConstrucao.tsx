import { BotaoLink } from "./Botao";
import { Recibo } from "./Recibo";

/** Ocupa o lugar de uma seção que ainda vai ser construída. */
export function EmConstrucao({ titulo, descricao }: { titulo: string; descricao: string }) {
  return (
    <div className="mx-auto max-w-3xl px-5 py-16">
      <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">{titulo}</h1>
      <p className="mt-4 text-lg text-tinta-2">{descricao}</p>
      <Recibo className="mt-10" rotulo="Em construção">
        <p className="text-tinta-2">
          Esta seção ainda está sendo montada. A API que ela usa já está no ar.
        </p>
        <div className="mt-5">
          <BotaoLink href="/" variante="contorno">
            Voltar ao início
          </BotaoLink>
        </div>
      </Recibo>
    </div>
  );
}
