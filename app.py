import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import urllib.parse
import csv
from io import BytesIO
import os

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(page_title="Gestão CCBS", page_icon="💰", layout="wide")

# --- LIGA/DESLIGA MODO NOTURNO (FORÇADO CSS) ---
with st.sidebar:
    tema_noturno = st.toggle("🌙 Modo Noturno", value=False)
    
if tema_noturno:
    # FORÇA MODO ESCURO
    st.markdown("""
        <style>
        .stApp, .main { background-color: #121212 !important; }
        [data-testid="stSidebar"] { background-color: #1E1E1E !important; }
        [data-testid="stHeader"] { background-color: #121212 !important; }
        p, h1, h2, h3, h4, h5, h6, label, div[data-testid="stMetricValue"] { color: #FFFFFF !important; }
        </style>
        """, unsafe_allow_html=True)
else:
    # FORÇA MODO CLARO (BRANCO TOTAL)
    st.markdown("""
        <style>
        .stApp, .main { background-color: #FFFFFF !important; }
        [data-testid="stSidebar"] { background-color: #F0F2F6 !important; }
        [data-testid="stHeader"] { background-color: #FFFFFF !important; }
        p, h1, h2, h3, h4, h5, h6, label, div[data-testid="stMetricValue"] { color: #000000 !important; }
        </style>
        """, unsafe_allow_html=True)

# --- INICIALIZAÇÃO DE VARIÁVEIS DE SESSÃO ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'edit_mode' not in st.session_state:
    st.session_state.edit_mode = False
if 'edit_id' not in st.session_state:
    st.session_state.edit_id = None

# --- BANCO DE DADOS ---
def conectar_db():
    conn = sqlite3.connect('devedores_web.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS devedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT, contato TEXT, nascimento TEXT,
            dia_vencimento INTEGER, valor REAL, valor_liquido REAL, recorrente TEXT, ultimo_pagamento TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS usuarios (usuario TEXT PRIMARY KEY, senha TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS historico (
            id INTEGER PRIMARY KEY AUTOINCREMENT, devedor_id INTEGER, data_pagamento TEXT,
            valor_pago REAL, obs TEXT, FOREIGN KEY(devedor_id) REFERENCES devedores(id))''')
    
    cursor.execute("SELECT * FROM usuarios")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO usuarios (usuario, senha) VALUES ('admin', '1234')")
    conn.commit()
    return conn

# --- FUNÇÕES DE LÓGICA E FERIADOS ---
def verificar_se_pagou(ult):
    if not ult or ult == "-" or ult == "None" or pd.isna(ult): return False
    try:
        d = datetime.strptime(ult, "%d/%m/%Y")
        return d.month == datetime.now().month and d.year == datetime.now().year
    except: return False

def obter_feriados_brasil(ano):
    # Feriados Fixos Nacionais
    feriados = {
        (1, 1): "Ano Novo (Confraternização Universal)", 
        (4, 21): "Tiradentes", 
        (5, 1): "Dia do Trabalhador",
        (9, 7): "Independência do Brasil", 
        (10, 12): "Nossa Sra. Aparecida", 
        (11, 2): "Finados",
        (11, 15): "Proclamação da República", 
        (11, 20): "Dia da Consciência Negra", 
        (12, 24): "Véspera de Natal (Ponto Facultativo)",
        (12, 25): "Natal",
        (12, 31): "Véspera de Ano Novo (Ponto Facultativo)"
    }
    
    # Cálculo da Páscoa e Feriados Móveis (Matemática Oficial)
    a = ano % 19; b = ano // 100; c = ano % 100; d = b // 4; e = b % 4; f = (b + 8) // 25
    g = (b - f + 1) // 3; h = (19 * a + b - d - g + 15) % 30; i = c // 4; k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    mes_pascoa = (h + l - 7 * m + 114) // 31; dia_pascoa = ((h + l - 7 * m + 114) % 31) + 1
    
    data_pascoa = datetime(ano, mes_pascoa, dia_pascoa)
    segunda_carnaval = data_pascoa - timedelta(days=48)
    terca_carnaval = data_pascoa - timedelta(days=47)
    quarta_cinzas = data_pascoa - timedelta(days=46)
    sexta_santa = data_pascoa - timedelta(days=2)
    corpus_christi = data_pascoa + timedelta(days=60)
    
    # Adicionando Feriados Móveis ao Dicionário
    feriados[(data_pascoa.month, data_pascoa.day)] = "Páscoa"
    feriados[(segunda_carnaval.month, segunda_carnaval.day)] = "Carnaval (Segunda-feira)"
    feriados[(terca_carnaval.month, terca_carnaval.day)] = "Carnaval (Terça-feira)"
    feriados[(quarta_cinzas.month, quarta_cinzas.day)] = "Quarta-feira de Cinzas"
    feriados[(sexta_santa.month, sexta_santa.day)] = "Paixão de Cristo (Sexta-Feira Santa)"
    feriados[(corpus_christi.month, corpus_christi.day)] = "Corpus Christi"
    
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
                conn = conectar_db()
                cur = conn.cursor()
                cur.execute("SELECT * FROM usuarios WHERE usuario=? AND senha=?", (usuario, senha))
                if cur.fetchone():
                    st.session_state.logged_in = True
                    st.rerun()
                else:
                    st.error("Usuário ou senha incorretos.")
                conn.close()

        with st.expander("Esqueci a Senha"):
            chave = st.text_input("Palavra-Chave Mestra:", type="password")
            if st.button("Resetar Sistema"):
                if chave.strip().lower() == "ccbs":
                    conn = conectar_db()
                    conn.execute("DELETE FROM usuarios")
                    conn.execute("INSERT INTO usuarios (usuario, senha) VALUES ('admin', '1234')")
                    conn.commit()
                    conn.close()
                    st.success("Sistema resetado! Faça login com: admin / 1234")
                else:
                    st.error("Chave incorreta.")
else:
    # ==========================================
    # TELA PRINCIPAL (LOGADO)
    # ==========================================
    conn = conectar_db()
    df = pd.read_sql_query("SELECT * FROM devedores", conn)
    
    # Adicionando colunas calculadas ao DataFrame
    if not df.empty:
        df['Pago_Mes'] = df['ultimo_pagamento'].apply(verificar_se_pagou)
        hoje = datetime.now().day
        df['Inadimplente'] = df.apply(lambda x: not x['Pago_Mes'] and pd.to_numeric(x['dia_vencimento'], errors='coerce') < hoje, axis=1)

    # --- MENU LATERAL CONTINUAÇÃO ---
    with st.sidebar:
        st.divider()
        st.header("🎯 Menu Principal")
        menu = st.radio("Navegação", ["🏠 Início", "📝 Novo Cadastro", "🔔 Alertas e Feriados", "⚙️ Configurações"])
        st.divider()
        if st.button("Sair do Sistema", type="primary"):
            st.session_state.logged_in = False
            st.rerun()

    # ==========================
    # PÁGINA: INÍCIO E TABELA
    # ==========================
    if menu == "🏠 Início":
        st.title("Gestão Financeira CCBS")

        # Métricas Dashboard
        recebido = df[df['Pago_Mes'] == True]['valor'].sum() if not df.empty else 0
        a_receber = df[df['Pago_Mes'] == False]['valor'].sum() if not df.empty else 0
        lucro_liq = df['valor_liquido'].sum() if not df.empty else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("✅ RECEBIDO", f"R$ {recebido:,.2f}")
        c2.metric("⚠️ A RECEBER", f"R$ {a_receber:,.2f}")
        c3.metric("📈 LUCRO LÍQUIDO", f"R$ {lucro_liq:,.2f}")

        # Filtros e Busca
        st.divider()
        col_busca, col_filtro = st.columns([2, 2])
        with col_busca:
            busca = st.text_input("🔍 Buscar Cliente por nome ou telefone (Aperte Enter)")
        with col_filtro:
            filtro = st.radio("Filtros de Tabela:", ["Todos", "✅ Pagos", "⚠️ Inadimplentes (Atrasados)"], horizontal=True)

        # Aplicar Filtros
        df_view = df.copy()
        if busca:
            df_view = df_view[df_view['nome'].str.contains(busca, case=False, na=False) | df_view['contato'].str.contains(busca, case=False, na=False)]
        
        if filtro == "✅ Pagos":
            df_view = df_view[df_view['Pago_Mes'] == True]
        elif filtro == "⚠️ Inadimplentes (Atrasados)":
            df_view = df_view[df_view['Inadimplente'] == True]

        # Exibir Tabela
        if not df_view.empty:
            df_view['Status'] = df_view['Pago_Mes'].map({True: "🟢 PAGO", False: "🔴 PENDENTE"})
            st.dataframe(df_view[['id', 'Status', 'nome', 'contato', 'dia_vencimento', 'valor', 'ultimo_pagamento']], hide_index=True, use_container_width=True)
        else:
            st.info("Nenhum cliente encontrado com os filtros atuais.")

        st.divider()

        # Ações do Cliente Selecionado
        st.subheader("⚙️ Ações do Cliente")
        if not df.empty:
            cliente_escolhido = st.selectbox("Selecione um cliente da lista geral para ações:", df['nome'].tolist())
            
            if cliente_escolhido:
                dados_cli = df[df['nome'] == cliente_escolhido].iloc[0]
                id_cli = str(dados_cli['id'])
                
                b1, b2, b3, b4, b5, b6 = st.columns(6)
                
                # 1. PAGAR
                if b1.button("💰 PAGAR", use_container_width=True):
                    hoje_str = datetime.now().strftime("%d/%m/%Y")
                    conn.execute("UPDATE devedores SET ultimo_pagamento = ? WHERE id = ?", (hoje_str, id_cli))
                    conn.execute("INSERT INTO historico (devedor_id, data_pagamento, valor_pago, obs) VALUES (?, ?, ?, ?)", 
                                 (id_cli, hoje_str, dados_cli['valor'], "Mensalidade via Web"))
                    conn.commit()
                    st.success(f"Pagamento de {cliente_escolhido} salvo!")
                    st.rerun()

                # 2. EDITAR
                if b2.button("✏️ EDITAR", use_container_width=True):
                    st.session_state.edit_mode = True
                    st.session_state.edit_id = id_cli

                # 3. WHATSAPP
                tel = "".join(filter(str.isdigit, str(dados_cli['contato'])))
                if len(tel) >= 10:
                    if not tel.startswith("55"): tel = "55" + tel
                    msg = urllib.parse.quote(f"Olá {cliente_escolhido}, tudo bem?\nLembrete da mensalidade.\nValor: R$ {dados_cli['valor']}\nVencimento: dia {dados_cli['dia_vencimento']}.")
                    b3.link_button("📱 ZAP", f"https://wa.me/{tel}?text={msg}", use_container_width=True)
                else:
                    b3.button("📱 ZAP", disabled=True, help="Sem telefone")

                # 4. RECIBO
                if b4.button("🖨️ RECIBO", use_container_width=True):
                    dt_pgto = dados_cli['ultimo_pagamento'] if verificar_se_pagou(dados_cli['ultimo_pagamento']) else datetime.now().strftime("%d/%m/%Y")
                    html = f"<h2>RECIBO DE PAGAMENTO</h2><p>Recebemos de <strong>{cliente_escolhido}</strong> a quantia de R$ {dados_cli['valor']}.</p><p>Data: {dt_pgto}</p>"
                    st.download_button(label="📥 Baixar", data=html, file_name=f"recibo_{cliente_escolhido}.html", mime="text/html", use_container_width=True)

                # 5. EXTRATO
                if b5.button("📋 EXTRATO", use_container_width=True):
                    hist = pd.read_sql_query(f"SELECT data_pagamento, valor_pago, obs FROM historico WHERE devedor_id={id_cli}", conn)
                    html_hist = f"<h2>Extrato: {cliente_escolhido}</h2>" + hist.to_html(index=False)
                    st.download_button(label="📥 Baixar", data=html_hist, file_name=f"extrato_{cliente_escolhido}.html", mime="text/html", use_container_width=True)

                # 6. EXCLUIR
                if b6.button("🗑️ EXCLUIR", type="primary", use_container_width=True):
                    conn.execute("DELETE FROM devedores WHERE id=?", (id_cli,))
                    conn.commit()
                    st.rerun()

        # FORMULÁRIO DE EDIÇÃO OCULTO
        if st.session_state.edit_mode:
            st.markdown("### Atualizar Dados do Cliente")
            dados_edit = df[df['id'] == int(st.session_state.edit_id)].iloc[0]
            with st.form("form_edicao"):
                e_nome = st.text_input("Nome", dados_edit['nome'])
                e_cont = st.text_input("Contato", dados_edit['contato'])
                e_nasc = st.text_input("Nascimento", dados_edit['nascimento'])
                e_dia = st.number_input("Dia", 1, 31, int(dados_edit['dia_vencimento'] or 1))
                e_vb = st.number_input("Bruto (R$)", value=float(dados_edit['valor'] or 0))
                e_vl = st.number_input("Líquido (R$)", value=float(dados_edit['valor_liquido'] or 0))
                
                col_s, col_c = st.columns(2)
                if col_s.form_submit_button("SALVAR ALTERAÇÕES", type="primary"):
                    conn.execute("UPDATE devedores SET nome=?, contato=?, nascimento=?, dia_vencimento=?, valor=?, valor_liquido=? WHERE id=?", 
                                 (e_nome, e_cont, e_nasc, e_dia, e_vb, e_vl, st.session_state.edit_id))
                    conn.commit()
                    st.session_state.edit_mode = False
                    st.rerun()
                if col_c.form_submit_button("CANCELAR"):
                    st.session_state.edit_mode = False
                    st.rerun()

    # ==========================
    # PÁGINA: NOVO CADASTRO
    # ==========================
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
                    conn.execute("INSERT INTO devedores (nome, contato, nascimento, dia_vencimento, valor, valor_liquido, recorrente) VALUES (?,?,?,?,?,?,?)",
                                 (nome, contato, nasc, dia_venc, valor_bruto, valor_liquido, recorrente))
                    conn.commit()
                    st.success("Cadastrado com sucesso!")
                else:
                    st.error("O campo Nome é obrigatório.")

    # ==========================
    # PÁGINA: ALERTAS (10 DIAS) E FERIADOS
    # ==========================
    elif menu == "🔔 Alertas e Feriados":
        st.title("🔔 Alertas: Próximos 10 Dias")
        
        hoje_d = datetime.now().day
        mes_atual = datetime.now().month
        ano_atual = datetime.now().year
        limite = hoje_d + 10
        
        proximos = df[(df['Pago_Mes'] == False) & (pd.to_numeric(df['dia_vencimento'], errors='coerce') >= hoje_d) & (pd.to_numeric(df['dia_vencimento'], errors='coerce') <= limite)]
        
        if not proximos.empty:
            for _, r in proximos.sort_values(by='dia_vencimento').iterrows():
                cor = "🔴" if int(r['dia_vencimento']) == hoje_d else "🟠"
                st.markdown(f"**{cor} Dia {int(r['dia_vencimento']):02d}:** {r['nome']} - R$ {r['valor']}")
        else:
            st.success("Nenhum vencimento pendente para os próximos 10 dias!")

        st.divider()
        st.subheader("🏖️ Feriados Nacionais Deste Mês")
        feriados = obter_feriados_brasil(ano_atual)
        feriados_mes = {k: v for k, v in feriados.items() if k[0] == mes_atual}
        
        if feriados_mes:
            # Ordenar os feriados por dia
            for data, nome in sorted(feriados_mes.items(), key=lambda item: item[0][1]):
                st.info(f"📅 Dia {data[1]:02d}/{data[0]:02d}: **{nome}**")
        else:
            st.write("Nenhum feriado nacional neste mês.")

    # ==========================
    # PÁGINA: CONFIGURAÇÕES
    # ==========================
    elif menu == "⚙️ Configurações":
        st.title("⚙️ Configurações e Segurança")
        
        st.subheader("🔑 Alterar Senha")
        with st.form("form_senha"):
            s_atual = st.text_input("Senha Atual", type="password")
            n_user = st.text_input("Novo Usuário")
            n_senha = st.text_input("Nova Senha", type="password")
            if st.form_submit_button("Mudar Credenciais"):
                cur = conn.cursor()
                cur.execute("SELECT * FROM usuarios WHERE senha=?", (s_atual,))
                if cur.fetchone():
                    conn.execute("DELETE FROM usuarios")
                    conn.execute("INSERT INTO usuarios (usuario, senha) VALUES (?, ?)", (n_user, n_senha))
                    conn.commit()
                    st.success("Credenciais alteradas com sucesso!")
                else:
                    st.error("Senha atual incorreta.")

        st.divider()
        st.subheader("📥 Exportação e Download de Backup")
        
        col1, col2 = st.columns(2)
        # Exportar Excel
        if not df.empty:
            csv_data = df.to_csv(index=False, sep=";").encode('utf-8-sig')
            col1.download_button(label="📊 Baixar Tabela em Excel (CSV)", data=csv_data, file_name="clientes_ccbs.csv", mime="text/csv", use_container_width=True)
            
        # Baixar Banco de Dados (Backup Web)
        try:
            with open("devedores_web.db", "rb") as f:
                db_data = f.read()
            col2.download_button(label="☁️ Fazer Backup do Sistema (.db)", data=db_data, file_name=f"backup_ccbs_{datetime.now().strftime('%Y%m%d')}.db", mime="application/octet-stream", use_container_width=True)
        except:
            col2.error("Arquivo de banco de dados não encontrado.")

        # --- SEÇÃO: RESTAURAR BACKUP ---
        st.divider()
        st.subheader("♻️ Restaurar Backup")
        st.warning("⚠️ Atenção: Fazer o upload de um backup irá substituir TODOS os dados atuais do sistema pelo arquivo enviado.")
        
        arquivo_upload = st.file_uploader("Selecione o seu arquivo de backup (.db)", type=["db"])
        
        if arquivo_upload is not None:
            if st.button("🚨 CONFIRMAR RESTAURAÇÃO DE BACKUP", type="primary"):
                try:
                    with open("devedores_web.db", "wb") as f:
                        f.write(arquivo_upload.read())
                    st.success("✅ Backup restaurado com sucesso! A página será atualizada para carregar os novos dados.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao tentar restaurar o backup: {e}")

    conn.close()
