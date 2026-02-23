import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import urllib.parse
from supabase import create_client, Client
import os

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(page_title="Gestão CCBS", page_icon="💰", layout="wide")

# --- LIGA/DESLIGA MODO NOTURNO ---
with st.sidebar:
    tema_noturno = st.toggle("🌙 Modo Noturno", value=False)
    
if tema_noturno:
    st.markdown("""<style>.stApp, .main { background-color: #121212 !important; } [data-testid="stSidebar"] { background-color: #1E1E1E !important; } [data-testid="stHeader"] { background-color: #121212 !important; } p, h1, h2, h3, h4, h5, h6, label, div[data-testid="stMetricValue"] { color: #FFFFFF !important; }</style>""", unsafe_allow_html=True)
else:
    st.markdown("""<style>.stApp, .main { background-color: #FFFFFF !important; } [data-testid="stSidebar"] { background-color: #F0F2F6 !important; } [data-testid="stHeader"] { background-color: #FFFFFF !important; } p, h1, h2, h3, h4, h5, h6, label, div[data-testid="stMetricValue"] { color: #000000 !important; }</style>""", unsafe_allow_html=True)

# --- INICIALIZAÇÃO E CONEXÃO SUPABASE ---
if 'logged_in' not in st.session_state: st.session_state.logged_in = False
if 'edit_mode' not in st.session_state: st.session_state.edit_mode = False
if 'edit_id' not in st.session_state: st.session_state.edit_id = None

@st.cache_resource
def init_connection():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

try:
    supabase = init_connection()
except Exception as e:
    st.error("Erro ao conectar ao banco de dados Supabase. Verifique os Secrets.")
    st.stop()

# --- FUNÇÕES ---
def verificar_se_pagou(ult):
    if not ult or ult == "-" or ult == "None" or pd.isna(ult): return False
    try:
        d = datetime.strptime(ult, "%d/%m/%Y")
        return d.month == datetime.now().month and d.year == datetime.now().year
    except: return False

def obter_feriados_brasil(ano):
    feriados = {(1, 1): "Ano Novo", (4, 21): "Tiradentes", (5, 1): "Trabalhador", (9, 7): "Independência", (10, 12): "Aparecida", (11, 2): "Finados", (11, 15): "República", (11, 20): "Consciência Negra", (12, 24): "Véspera de Natal", (12, 25): "Natal", (12, 31): "Véspera de Ano Novo"}
    a=ano%19; b=ano//100; c=ano%100; d=b//4; e=b%4; f=(b+8)//25; g=(b-f+1)//3; h=(19*a+b-d-g+15)%30; i=c//4; k=c%4; l=(32+2*e+2*i-h-k)%7; m=(a+11*h+22*l)//451; mes_pascoa=(h+l-7*m+114)//31; dia_pascoa=((h+l-7*m+114)%31)+1
    dt_p = datetime(ano, mes_pascoa, dia_pascoa)
    feriados[(dt_p.month, dt_p.day)] = "Páscoa"
    feriados[((dt_p - timedelta(days=47)).month, (dt_p - timedelta(days=47)).day)] = "Carnaval (Terça)"
    feriados[((dt_p - timedelta(days=2)).month, (dt_p - timedelta(days=2)).day)] = "Sexta-Feira Santa"
    feriados[((dt_p + timedelta(days=60)).month, (dt_p + timedelta(days=60)).day)] = "Corpus Christi"
    return feriados

# --- TELA DE LOGIN ---
if not st.session_state.logged_in:
    st.markdown("<h1 style='text-align: center;'>🔐 Acesso Restrito - CCBS</h1>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            submit = st.form_submit_button("ENTRAR", use_container_width=True)
            if submit:
                res = supabase.table('usuarios').select('*').eq('usuario', usuario).eq('senha', senha).execute()
                if len(res.data) > 0:
                    st.session_state.logged_in = True
                    st.rerun()
                else: st.error("Usuário ou senha incorretos.")
        with st.expander("Esqueci a Senha"):
            chave = st.text_input("Palavra-Chave Mestra:", type="password")
            if st.button("Resetar Sistema"):
                if chave.strip().lower() == "ccbs":
                    users = supabase.table('usuarios').select('usuario').execute().data
                    for u in users: supabase.table('usuarios').delete().eq('usuario', u['usuario']).execute()
                    supabase.table('usuarios').insert({'usuario': 'admin', 'senha': '1234'}).execute()
                    st.success("Sistema resetado! Faça login com: admin / 1234")
                else: st.error("Chave incorreta.")
else:
    # ==========================
    # TELA PRINCIPAL (LOGADO)
    # ==========================
    dados = supabase.table('devedores').select('*').order('dia_vencimento').execute().data
    df = pd.DataFrame(dados)
    
    if not df.empty:
        df['Pago_Mes'] = df['ultimo_pagamento'].apply(verificar_se_pagou)
        hoje = datetime.now().day
        df['Inadimplente'] = df.apply(lambda x: not x['Pago_Mes'] and pd.to_numeric(x['dia_vencimento'], errors='coerce') < hoje, axis=1)

    with st.sidebar:
        st.divider(); st.header("🎯 Menu Principal")
        menu = st.radio("Navegação", ["🏠 Início", "📝 Novo Cadastro", "🔔 Alertas e Feriados", "⚙️ Configurações"])
        st.divider()
        if st.button("Sair do Sistema", type="primary"):
            st.session_state.logged_in = False
            st.rerun()

    if menu == "🏠 Início":
        st.title("Gestão Financeira CCBS")
        recebido = df[df['Pago_Mes'] == True]['valor'].sum() if not df.empty else 0
        a_receber = df[df['Pago_Mes'] == False]['valor'].sum() if not df.empty else 0
        lucro_liq = df['valor_liquido'].sum() if not df.empty else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("✅ RECEBIDO", f"R$ {recebido:,.2f}"); c2.metric("⚠️ A RECEBER", f"R$ {a_receber:,.2f}"); c3.metric("📈 LUCRO LÍQUIDO", f"R$ {lucro_liq:,.2f}")

        st.divider()
        col_busca, col_filtro = st.columns([2, 2])
        with col_busca: busca = st.text_input("🔍 Buscar Cliente (Aperte Enter)")
        with col_filtro: filtro = st.radio("Filtros de Tabela:", ["Todos", "✅ Pagos", "⚠️ Inadimplentes (Atrasados)"], horizontal=True)

        df_view = df.copy()
        if busca and not df_view.empty: df_view = df_view[df_view['nome'].str.contains(busca, case=False, na=False) | df_view['contato'].str.contains(busca, case=False, na=False)]
        if filtro == "✅ Pagos": df_view = df_view[df_view['Pago_Mes'] == True]
        elif filtro == "⚠️ Inadimplentes (Atrasados)": df_view = df_view[df_view['Inadimplente'] == True]

        if not df_view.empty:
            df_view['Status'] = df_view['Pago_Mes'].map({True: "🟢 PAGO", False: "🔴 PENDENTE"})
            st.dataframe(df_view[['id', 'Status', 'nome', 'contato', 'dia_vencimento', 'valor', 'ultimo_pagamento']], hide_index=True, use_container_width=True)
        else: st.info("Nenhum cliente encontrado com os filtros atuais.")

        st.divider()
        st.subheader("⚙️ Ações do Cliente")
        if not df.empty:
            cliente_escolhido = st.selectbox("Selecione um cliente da lista geral para ações:", df['nome'].tolist())
            if cliente_escolhido:
                dados_cli = df[df['nome'] == cliente_escolhido].iloc[0]
                id_cli = int(dados_cli['id'])
                
                b1, b2, b3, b4, b5, b6 = st.columns(6)
                if b1.button("💰 PAGAR", use_container_width=True):
                    hoje_str = datetime.now().strftime("%d/%m/%Y")
                    supabase.table('devedores').update({'ultimo_pagamento': hoje_str}).eq('id', id_cli).execute()
                    supabase.table('historico').insert({'devedor_id': id_cli, 'data_pagamento': hoje_str, 'valor_pago': float(dados_cli['valor']), 'obs': "Mensalidade Web"}).execute()
                    st.success(f"Pagamento salvo!")
                    st.rerun()

                if b2.button("✏️ EDITAR", use_container_width=True):
                    st.session_state.edit_mode = True
                    st.session_state.edit_id = id_cli

                tel = "".join(filter(str.isdigit, str(dados_cli['contato'])))
                if len(tel) >= 10:
                    if not tel.startswith("55"): tel = "55" + tel
                    msg = urllib.parse.quote(f"Olá {cliente_escolhido}, tudo bem?\nLembrete da mensalidade.\nValor: R$ {dados_cli['valor']}\nVencimento: dia {dados_cli['dia_vencimento']}.")
                    b3.link_button("📱 ZAP", f"https://wa.me/{tel}?text={msg}", use_container_width=True)
                else: b3.button("📱 ZAP", disabled=True)

                if b4.button("🖨️ RECIBO", use_container_width=True):
                    dt_pgto = dados_cli['ultimo_pagamento'] if verificar_se_pagou(dados_cli['ultimo_pagamento']) else datetime.now().strftime("%d/%m/%Y")
                    html = f"<h2>RECIBO DE PAGAMENTO</h2><p>Recebemos de <strong>{cliente_escolhido}</strong> a quantia de R$ {dados_cli['valor']}.</p><p>Data: {dt_pgto}</p>"
                    st.download_button(label="📥 Baixar", data=html, file_name=f"recibo.html", mime="text/html", use_container_width=True)

                if b5.button("📋 EXTRATO", use_container_width=True):
                    hist_data = supabase.table('historico').select('data_pagamento, valor_pago, obs').eq('devedor_id', id_cli).execute().data
                    if hist_data:
                        html_hist = f"<h2>Extrato: {cliente_escolhido}</h2>" + pd.DataFrame(hist_data).to_html(index=False)
                        st.download_button(label="📥 Baixar", data=html_hist, file_name=f"extrato.html", mime="text/html", use_container_width=True)
                    else: st.warning("Sem histórico.")

                if b6.button("🗑️ EXCLUIR", type="primary", use_container_width=True):
                    supabase.table('devedores').delete().eq('id', id_cli).execute()
                    st.rerun()

        if st.session_state.edit_mode:
            st.markdown("### Atualizar Dados do Cliente")
            dados_edit = df[df['id'] == st.session_state.edit_id].iloc[0]
            with st.form("form_edicao"):
                e_nome = st.text_input("Nome", dados_edit['nome'])
                e_cont = st.text_input("Contato", dados_edit['contato'])
                e_nasc = st.text_input("Nascimento", dados_edit['nascimento'])
                e_dia = st.number_input("Dia", 1, 31, int(dados_edit['dia_vencimento'] or 1))
                e_vb = st.number_input("Bruto (R$)", value=float(dados_edit['valor'] or 0))
                e_vl = st.number_input("Líquido (R$)", value=float(dados_edit['valor_liquido'] or 0))
                col_s, col_c = st.columns(2)
                if col_s.form_submit_button("SALVAR ALTERAÇÕES", type="primary"):
                    supabase.table('devedores').update({'nome': e_nome, 'contato': e_cont, 'nascimento': e_nasc, 'dia_vencimento': e_dia, 'valor': e_vb, 'valor_liquido': e_vl}).eq('id', st.session_state.edit_id).execute()
                    st.session_state.edit_mode = False; st.rerun()
                if col_c.form_submit_button("CANCELAR"):
                    st.session_state.edit_mode = False; st.rerun()

    elif menu == "📝 Novo Cadastro":
        st.title("📝 Cadastrar Cliente")
        with st.form("form_cadastro", clear_on_submit=True):
            col1, col2 = st.columns(2)
            nome = col1.text_input("Nome Completo *")
            contato = col2.text_input("Telefone / WhatsApp")
            nasc = col1.text_input("Nascimento (DD/MM/AAAA)")
            dia_venc = col2.number_input("Dia de Vencimento (1-31)", min_value=1, max_value=31)
            valor_bruto = col1.number_input("Valor Bruto (R$)", min_value=0.0, step=10.0)
            valor_liquido = col2.number_input("Valor Líquido (R$)", min_value=0.0, step=10.0)
            recorrente = st.selectbox("Recorrente?", ["Sim", "Não"])
            if st.form_submit_button("Salvar Novo Cliente", type="primary"):
                if nome:
                    supabase.table('devedores').insert({'nome': nome, 'contato': contato, 'nascimento': nasc, 'dia_vencimento': dia_venc, 'valor': valor_bruto, 'valor_liquido': valor_liquido, 'recorrente': recorrente}).execute()
                    st.success("Cadastrado com sucesso!")
                else: st.error("O campo Nome é obrigatório.")

    elif menu == "🔔 Alertas e Feriados":
        st.title("🔔 Alertas: Próximos 10 Dias")
        hoje_d = datetime.now().day; limite = hoje_d + 10
        if not df.empty:
            proximos = df[(df['Pago_Mes'] == False) & (pd.to_numeric(df['dia_vencimento'], errors='coerce') >= hoje_d) & (pd.to_numeric(df['dia_vencimento'], errors='coerce') <= limite)]
            if not proximos.empty:
                for _, r in proximos.sort_values(by='dia_vencimento').iterrows():
                    cor = "🔴" if int(r['dia_vencimento']) == hoje_d else "🟠"
                    st.markdown(f"**{cor} Dia {int(r['dia_vencimento']):02d}:** {r['nome']} - R$ {r['valor']}")
            else: st.success("Nenhum vencimento pendente!")
        st.divider(); st.subheader("🏖️ Feriados Nacionais Deste Mês")
        feriados = obter_feriados_brasil(datetime.now().year)
        feriados_mes = {k: v for k, v in feriados.items() if k[0] == datetime.now().month}
        if feriados_mes:
            for data, n in sorted(feriados_mes.items(), key=lambda item: item[0][1]): st.info(f"📅 Dia {data[1]:02d}/{data[0]:02d}: **{n}**")
        else: st.write("Nenhum feriado nacional neste mês.")

    elif menu == "⚙️ Configurações":
        st.title("⚙️ Configurações e Segurança")
        st.subheader("🔑 Alterar Senha")
        with st.form("form_senha"):
            s_atual = st.text_input("Senha Atual", type="password")
            n_user = st.text_input("Novo Usuário")
            n_senha = st.text_input("Nova Senha", type="password")
            if st.form_submit_button("Mudar Credenciais"):
                chk = supabase.table('usuarios').select('*').eq('senha', s_atual).execute()
                if len(chk.data) > 0:
                    users = supabase.table('usuarios').select('usuario').execute().data
                    for u in users: supabase.table('usuarios').delete().eq('usuario', u['usuario']).execute()
                    supabase.table('usuarios').insert({'usuario': n_user, 'senha': n_senha}).execute()
                    st.success("Credenciais alteradas com sucesso!")
                else: st.error("Senha atual incorreta.")

        st.divider()
        st.subheader("📥 Exportação para Excel")
        if not df.empty:
            csv_data = df.to_csv(index=False, sep=";").encode('utf-8-sig')
            st.download_button(label="📊 Baixar Todos os Clientes (CSV)", data=csv_data, file_name="clientes_ccbs.csv", mime="text/csv", use_container_width=True)
            st.success("Nota: Como o banco de dados agora está na nuvem (Supabase), não é mais necessário fazer upload/download de arquivos .db de backup. Seus dados estão seguros na nuvem da AWS via Supabase!")
