import { Botao } from "@/componentes/Botao";
import { Recibo } from "@/componentes/Recibo";

/** Estado de espera enquanto a API responde. */
export function Carregando({ texto }: { texto: string }) {
  return (
    <p role="status" className="mt-10 font-mono text-sm text-tinta-3">
      {texto}
    </p>
  );
}

/** Erro da API (a mensagem já chega em português) com caminho para tentar de novo. */
export function TelaDeErro({
  mensagem,
  aoTentar,
}: {
  mensagem: string;
  aoTentar: () => void;
}) {
  return (
    <Recibo className="mt-10" rotulo="Erro">
      <p className="text-tinta-2">{mensagem}</p>
      <div className="mt-5">
        <Botao variante="contorno" onClick={aoTentar}>
          Tentar de novo
        </Botao>
      </div>
    </Recibo>
  );
}
