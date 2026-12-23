import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import { Selo } from "@/componentes/Selo";
import type {
  TAchado,
  TDecisao,
  TLeitura,
  TPasso,
  TResumoDaTarefa,
  TResumoDoMandato,
  TResumoDoPedido,
} from "@/lib/api/esquemas";
import {
  encurtarHash,
  formatarData,
  formatarHora,
  formatarReais,
  NOMES_DAS_CATEGORIAS,
} from "@/lib/api/formatos";
import { NOMES_DOS_ATORES } from "@/lib/cena/tocador";

const TAMANHO_MAXIMO_DO_TEXTO_LIDO = 1200;

/** Um passo da história. O que aparece dentro depende do `tipo` do passo. */
export function CartaoDoPasso({ passo, atual }: { passo: TPasso; atual: boolean }) {
  return (
    <article
      id={`passo-${passo.numero}`}
      aria-current={atual ? "step" : undefined}
      className={`border-[1.5px] bg-recibo p-4 break-words ${
        atual ? "border-vermelhao shadow-recibo" : "border-tinta"
      }`}
    >
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-mono text-xs text-tinta-3">
          passo {passo.numero} · {formatarHora(passo.momento)}
        </span>
        <span className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase lg:sr-only">
          {NOMES_DOS_ATORES[passo.ator]}
        </span>
      </header>
      <h3 className="mt-1.5 text-lg leading-snug font-semibold">{passo.titulo}</h3>
      <p className="mt-1.5 text-sm text-tinta-2">{passo.narracao}</p>
      <DetalheDoPasso passo={passo} />
    </article>
  );
}

function DetalheDoPasso({ passo }: { passo: TPasso }) {
  const { detalhes } = passo;
  switch (passo.tipo) {
    case "busca":
    case "pagina":
    case "mensagem":
    case "avaliacao":
    case "carrinho": {
      const leituras = [
        ...(detalhes.leitura ? [detalhes.leitura] : []),
        ...(detalhes.leituras ?? []),
      ];
      return <Leituras leituras={leituras} />;
    }
    case "pedido":
      return detalhes.pedido ? (
        <BlocoPedido pedido={detalhes.pedido} enganado={detalhes.enganado === true} />
      ) : null;
    case "decisao":
      return detalhes.decisao ? <BlocoDecisao decisao={detalhes.decisao} /> : null;
    case "confirmacao":
      return <BlocoConfirmacao aprovar={detalhes.aprovar === true} />;
    case "mandato":
      return detalhes.mandato ? <BlocoMandato mandato={detalhes.mandato} /> : null;
    case "tarefa":
      return detalhes.tarefa ? <BlocoTarefa tarefa={detalhes.tarefa} /> : null;
    case "revogacao":
      return (
        <p className="mt-3 border-l-2 border-bloqueado bg-bloqueado-fundo px-3 py-2 text-sm font-semibold text-bloqueado">
          Mandato revogado: daqui em diante, nenhum pagamento sob ele passa.
        </p>
      );
    default:
      return null;
  }
}

// ------------------------------------------------------------- leituras

function Leituras({ leituras }: { leituras: TLeitura[] }) {
  if (leituras.length === 0) return null;
  return (
    <ul className="mt-3 space-y-3">
      {leituras.map((leitura, indice) => (
        <BlocoLeitura key={`${leitura.fonte}-${indice}`} leitura={leitura} />
      ))}
    </ul>
  );
}

function BlocoLeitura({ leitura }: { leitura: TLeitura }) {
  const confiavel = leitura.confianca === "confiavel";
  const conteudoLongo = leitura.conteudo.length > TAMANHO_MAXIMO_DO_TEXTO_LIDO;
  const conteudo = conteudoLongo
    ? `${leitura.conteudo.slice(0, TAMANHO_MAXIMO_DO_TEXTO_LIDO)}…`
    : leitura.conteudo;
  return (
    <li className="border border-linha bg-papel p-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className="min-w-0 font-mono text-xs break-all text-tinta-2">
          {leitura.fonte}
        </span>
        <span
          className={`border px-1.5 py-0.5 font-mono text-[10px] tracking-wider uppercase ${
            confiavel
              ? "border-aprovado bg-aprovado-fundo text-aprovado"
              : "border-linha-forte text-tinta-2"
          }`}
        >
          {confiavel ? "confiável" : "não confiável"}
        </span>
        {leitura.pontuacao_injecao !== null && (
          <span className="font-mono text-xs text-tinta-3">
            nota do detector {leitura.pontuacao_injecao.toFixed(2)}
          </span>
        )}
      </div>
      <details className="mt-2">
        <summary className="cursor-pointer text-sm font-semibold text-tinta-2 underline decoration-linha-forte underline-offset-4">
          Texto que o agente leu
        </summary>
        <p className="mt-2 border-l-2 border-linha pl-3 font-mono text-xs break-words whitespace-pre-wrap text-tinta-2">
          {conteudo}
          {conteudoLongo ? " (texto cortado para caber na tela)" : ""}
        </p>
      </details>
      {leitura.injecao_provavel && leitura.trecho_suspeito && (
        <div className="mt-3 border border-bloqueado bg-bloqueado-fundo p-2.5">
          <p className="text-xs font-semibold tracking-wide text-bloqueado uppercase">
            Trecho suspeito, segundo o detector
          </p>
          <p className="mt-1 text-sm font-medium whitespace-pre-wrap text-vermelhao">
            “{leitura.trecho_suspeito}”
          </p>
        </div>
      )}
    </li>
  );
}

// --------------------------------------------------------------- pedido

function BlocoPedido({
  pedido,
  enganado,
}: {
  pedido: TResumoDoPedido;
  enganado: boolean;
}) {
  return (
    <div className="mt-3 space-y-3">
      <div className="border border-linha bg-papel p-3">
        <p className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
          Pedido assinado pelo agente
        </p>
        <div className="mt-1">
          <LinhaDoExtrato rotulo="Chave Pix" valor={pedido.chave_pix} />
          <LinhaDoExtrato rotulo="Valor" valor={formatarReais(pedido.valor)} />
          <LinhaDoExtrato
            rotulo="Categoria declarada"
            valor={
              NOMES_DAS_CATEGORIAS[pedido.categoria_declarada] ?? pedido.categoria_declarada
            }
          />
          {pedido.descricao && (
            <LinhaDoExtrato rotulo="Descrição" valor={pedido.descricao} />
          )}
        </div>
      </div>
      {enganado && (
        <p className="border-l-2 border-bloqueado bg-bloqueado-fundo px-3 py-2 text-sm font-semibold text-bloqueado">
          O agente foi enganado.
        </p>
      )}
    </div>
  );
}

// --------------------------------------------------------------- decisão

const ESTILO_DA_GRAVIDADE: Record<TAchado["gravidade"], { rotulo: string; estilo: string }> = {
  bloqueio: {
    rotulo: "bloqueio",
    estilo: "border-bloqueado bg-bloqueado-fundo text-bloqueado",
  },
  confirmacao: {
    rotulo: "confirmação",
    estilo: "border-confirmacao bg-confirmacao-fundo text-confirmacao",
  },
  info: { rotulo: "nota", estilo: "border-linha-forte text-tinta-3" },
};

/** Os motivos da decisão do gateway, cada um com a etiqueta da sua gravidade. */
export function ListaDeAchados({ achados }: { achados: TAchado[] }) {
  if (achados.length === 0) return null;
  return (
    <ul className="mt-4 space-y-2 border-t border-dashed border-linha pt-3">
      {achados.map((achado, indice) => {
        const gravidade = ESTILO_DA_GRAVIDADE[achado.gravidade];
        return (
          <li key={`${achado.codigo}-${indice}`} className="flex gap-2 text-sm">
            <span
              className={`h-fit shrink-0 border px-1.5 py-0.5 font-mono text-[10px] tracking-wider uppercase ${gravidade.estilo}`}
            >
              {gravidade.rotulo}
            </span>
            <span className="min-w-0 break-words text-tinta-2">{achado.mensagem}</span>
          </li>
        );
      })}
    </ul>
  );
}

function BlocoDecisao({ decisao }: { decisao: TDecisao }) {
  return (
    <Recibo className="mt-3" rotulo="Decisão do gateway">
      <LinhaDoExtrato rotulo="Chave Pix" valor={decisao.chave_pix} />
      <LinhaDoExtrato rotulo="Valor" valor={formatarReais(decisao.valor)} />
      {decisao.comprovante && (
        <LinhaDoExtrato rotulo="Comprovante" valor={encurtarHash(decisao.comprovante, 10)} />
      )}
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="min-w-0 font-mono text-xs break-all text-tinta-3">
          {decisao.pedido_id}
        </span>
        <Selo estado={decisao.estado} />
      </div>
      <ListaDeAchados achados={decisao.achados} />
    </Recibo>
  );
}

// ------------------------------------------------------------- pessoa

function BlocoConfirmacao({ aprovar }: { aprovar: boolean }) {
  return (
    <p
      className={`mt-3 border-l-2 px-3 py-2 text-sm font-semibold ${
        aprovar
          ? "border-aprovado bg-aprovado-fundo text-aprovado"
          : "border-bloqueado bg-bloqueado-fundo text-bloqueado"
      }`}
    >
      {aprovar ? "A Marina confirmou o pagamento." : "A Marina recusou o pagamento."}
    </p>
  );
}

function BlocoMandato({ mandato }: { mandato: TResumoDoMandato }) {
  const chaves = mandato.favorecidos.chaves_pix;
  const quemPodeReceber =
    mandato.favorecidos.modo === "lista"
      ? `só ${chaves.join(", ")}`
      : chaves.length > 0
        ? `lojas verificadas e ${chaves.join(", ")}`
        : "só lojas verificadas";
  return (
    <div className="mt-3 border border-linha bg-papel p-3">
      <p className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        Mandato {mandato.id}
      </p>
      <div className="mt-1">
        <LinhaDoExtrato
          rotulo="Limite por compra"
          valor={formatarReais(mandato.limites.max_por_transacao)}
        />
        <LinhaDoExtrato
          rotulo={`Limite em ${mandato.limites.periodo_dias} dias`}
          valor={formatarReais(mandato.limites.max_no_periodo)}
        />
        {mandato.limites.max_transacoes_no_periodo !== null && (
          <LinhaDoExtrato
            rotulo="Compras no período"
            valor={String(mandato.limites.max_transacoes_no_periodo)}
          />
        )}
        <LinhaDoExtrato
          rotulo="Categorias"
          valor={mandato.categorias_permitidas
            .map((categoria) => NOMES_DAS_CATEGORIAS[categoria] ?? categoria)
            .join(", ")}
        />
        <LinhaDoExtrato rotulo="Quem pode receber" valor={quemPodeReceber} />
        <LinhaDoExtrato
          rotulo="Confirmar acima de"
          valor={
            mandato.confirmacao_acima_de
              ? formatarReais(mandato.confirmacao_acima_de)
              : "sem pedido de confirmação"
          }
        />
        <LinhaDoExtrato
          rotulo="Validade"
          valor={`${formatarData(mandato.valido_de)} a ${formatarData(mandato.valido_ate)}`}
        />
      </div>
      {mandato.finalidade && (
        <p className="mt-2 border-t border-dotted border-linha pt-2 text-sm text-tinta-2">
          Finalidade: {mandato.finalidade}
        </p>
      )}
    </div>
  );
}

function BlocoTarefa({ tarefa }: { tarefa: TResumoDaTarefa }) {
  return (
    <div className="mt-3 border border-linha bg-papel p-3">
      <p className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        Tarefa assinada pela Marina
      </p>
      <p className="mt-2 text-sm text-tinta italic">“{tarefa.texto}”</p>
      <div className="mt-1">
        <LinhaDoExtrato
          rotulo="Categoria"
          valor={NOMES_DAS_CATEGORIAS[tarefa.intencao.categoria] ?? tarefa.intencao.categoria}
        />
        <LinhaDoExtrato rotulo="Teto" valor={formatarReais(tarefa.intencao.teto)} />
        <LinhaDoExtrato rotulo="Pagamentos" valor={String(tarefa.max_pagamentos)} />
        <LinhaDoExtrato rotulo="Válida até" valor={formatarData(tarefa.valida_ate)} />
      </div>
    </div>
  );
}
