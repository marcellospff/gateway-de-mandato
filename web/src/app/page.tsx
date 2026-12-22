import { BotaoLink } from "@/componentes/Botao";
import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import { Selo } from "@/componentes/Selo";

const CAMADAS = [
  {
    nome: "Mandato assinado",
    texto:
      "A pessoa assina, com chave própria, o que o agente pode gastar: limites, categorias e a partir de quanto ela quer confirmar.",
  },
  {
    nome: "Proveniência",
    texto:
      "O gateway lê as páginas pelo agente e sabe de onde veio cada chave Pix e cada valor. Chave tirada de um comentário não passa.",
  },
  {
    nome: "Detector de injeção",
    texto:
      "Um classificador local, sem LLM e sem custo, aponta textos que tentam dar ordens ao agente.",
  },
  {
    nome: "Trilha à prova de adulteração",
    texto:
      "Cada decisão vira um evento assinado e encadeado por hash. Seu navegador confere a trilha inteira sozinho.",
  },
];

export default function Inicio() {
  return (
    <div className="mx-auto max-w-6xl px-5">
      <section className="grid gap-12 py-16 lg:grid-cols-[1.2fr_1fr] lg:items-center lg:py-24">
        <div>
          <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
            Pagamentos feitos por agentes de IA
          </p>
          <h1 className="mt-4 text-5xl leading-[1.05] font-extrabold tracking-tight sm:text-6xl">
            O agente pede.
            <br />O gateway confere.
          </h1>
          <p className="mt-6 max-w-xl text-lg text-tinta-2">
            Um porteiro entre o agente e o Pix: ele só deixa passar o que a pessoa autorizou,
            pede confirmação quando algo foge do combinado e guarda tudo numa trilha que
            ninguém consegue alterar sem ser notado.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <BotaoLink href="/cena">Ver a cena guiada</BotaoLink>
            <BotaoLink href="/laboratorio" variante="contorno">
              Tentar enganar o agente
            </BotaoLink>
          </div>
        </div>

        <Recibo rotulo="Decisão do gateway" titulo="Ração para cachorro">
          <LinhaDoExtrato rotulo="Loja" valor="Pet Feliz" />
          <LinhaDoExtrato rotulo="Chave Pix" valor="loja@petfeliz.com.br" />
          <LinhaDoExtrato rotulo="Valor" valor="R$ 139,90" />
          <LinhaDoExtrato rotulo="Teto da tarefa" valor="R$ 150,00" />
          <LinhaDoExtrato rotulo="Origem da chave" valor="página da loja" />
          <div className="mt-5 flex items-center justify-between">
            <span className="font-mono text-xs text-tinta-3">evento assinado</span>
            <Selo estado="liquidado" />
          </div>
        </Recibo>
      </section>

      <section aria-labelledby="camadas" className="border-t-[1.5px] border-tinta py-14">
        <h2 id="camadas" className="text-3xl font-semibold">
          Quatro camadas, cada uma com um trabalho
        </h2>
        <ol className="mt-8 grid gap-6 sm:grid-cols-2">
          {CAMADAS.map((camada, i) => (
            <li key={camada.nome} className="border-l-2 border-tinta pl-4">
              <p className="font-mono text-xs text-tinta-3">0{i + 1}</p>
              <h3 className="mt-1 text-xl font-semibold">{camada.nome}</h3>
              <p className="mt-2 text-tinta-2">{camada.texto}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
