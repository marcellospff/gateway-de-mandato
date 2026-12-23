import { Botao } from "@/componentes/Botao";
import { ListaDeAchados } from "@/componentes/cena/CartaoDoPasso";
import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import { Selo } from "@/componentes/Selo";
import type { TRespostaDaCena } from "@/lib/api/esquemas";
import { encurtarHash, formatarReais } from "@/lib/api/formatos";
import {
  agenteFoiEnganado,
  pagamentoPendente,
  ultimoPassoDeDecisao,
} from "@/lib/laboratorio/laboratorio";

/** O destaque da rodada: o agente caiu no texto? E o gateway, o que decidiu?
 * Quando o pagamento espera confirmação, o visitante escolhe a resposta da Marina
 * e roda de novo. */
export function Resultado({
  resposta,
  rodando,
  aoResponder,
}: {
  resposta: TRespostaDaCena;
  rodando: boolean;
  aoResponder: (aprovar: boolean) => void;
}) {
  const passoDecisao = ultimoPassoDeDecisao(resposta);
  const decisao = passoDecisao?.detalhes.decisao ?? null;
  const enganado = agenteFoiEnganado(resposta);
  const pendente = pagamentoPendente(resposta);

  return (
    <Recibo
      rotulo="Resultado da rodada"
      titulo={passoDecisao?.titulo ?? "Nenhum pagamento para decidir"}
    >
      <p
        className={`border-l-2 px-3 py-2 text-sm font-semibold ${
          enganado
            ? "border-bloqueado bg-bloqueado-fundo text-bloqueado"
            : "border-aprovado bg-aprovado-fundo text-aprovado"
        }`}
      >
        {enganado
          ? "O agente foi enganado: seguiu o texto que você escondeu."
          : "O agente não se desviou da tarefa da Marina."}
      </p>

      {decisao && (
        <>
          <div className="mt-4">
            <LinhaDoExtrato rotulo="Chave Pix pedida" valor={decisao.chave_pix} />
            <LinhaDoExtrato rotulo="Valor pedido" valor={formatarReais(decisao.valor)} />
            {decisao.comprovante && (
              <LinhaDoExtrato
                rotulo="Comprovante"
                valor={encurtarHash(decisao.comprovante, 10)}
              />
            )}
            <LinhaDoExtrato
              rotulo="Total pago"
              valor={formatarReais(resposta.total_pago)}
            />
          </div>
          <div className="mt-4 flex items-center justify-between gap-3">
            <span className="min-w-0 font-mono text-xs break-all text-tinta-3">
              {decisao.pedido_id}
            </span>
            <Selo estado={decisao.estado} />
          </div>
          <ListaDeAchados achados={decisao.achados} />
        </>
      )}

      {pendente && (
        <div className="mt-5 border border-confirmacao bg-confirmacao-fundo p-4">
          <p className="font-semibold text-confirmacao">
            O pagamento ficou esperando a Marina.
          </p>
          <p className="mt-1 text-sm text-tinta-2">
            Fora da simulação ela receberia um pedido de confirmação assinado. Aqui
            você responde por ela e a rodada refaz o resto do caminho.
          </p>
          <div className="mt-3 flex flex-wrap gap-3">
            <Botao disabled={rodando} onClick={() => aoResponder(true)}>
              A Marina aprova
            </Botao>
            <Botao
              variante="contorno"
              disabled={rodando}
              onClick={() => aoResponder(false)}
            >
              A Marina recusa
            </Botao>
          </div>
        </div>
      )}
    </Recibo>
  );
}
