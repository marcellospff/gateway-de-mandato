import { BotaoLink } from "@/componentes/Botao";

export default function NaoEncontrada() {
  return (
    <div className="mx-auto max-w-3xl px-5 py-24">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">Erro 404</p>
      <h1 className="mt-3 text-4xl font-extrabold">Essa página não existe.</h1>
      <div className="mt-8">
        <BotaoLink href="/" variante="contorno">
          Voltar ao início
        </BotaoLink>
      </div>
    </div>
  );
}
