import dash
import traceback
from dash import dcc, html, Input, Output, State, dash_table
import dash_bootstrap_components as dbc
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
import json
import dash_cytoscape as cyto
from scipy import stats

cyto.load_extra_layouts()

# ── Carga de datos ─────────────────────────────────────────────────────────
adj      = pd.read_parquet('adjudicaciones_con_score.parquet')
prov_cl  = pd.read_parquet('resumen_proveedores_cluster.parquet')
metricas = pd.read_parquet('metricas_red_enriquecido.parquet')
aristas  = pd.read_parquet('aristas_red.parquet')

with open('departamento_coords.json', encoding='utf-8') as f:
    DEPT_COORDS = json.load(f)

# ── Inicializar la app ─────────────────────────────────────────────────────
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.FLATLY],
    suppress_callback_exceptions=True
)
app.title = "Dashboard de Riesgo — Contrataciones Públicas Perú 2025"

# ── Layout principal con pestañas ──────────────────────────────────────────
app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H2("🏛️ Dashboard de Riesgo — Contrataciones Públicas Perú 2025",
                        className="text-white bg-primary p-3 rounded"), width=12)
    ], className="mb-3"),

    dbc.Tabs([
        dbc.Tab(label="1. Exploración General", tab_id="tab-exploracion"),
        dbc.Tab(label="2. Análisis de Redes",   tab_id="tab-redes"),
        dbc.Tab(label="3. Detección Anomalías", tab_id="tab-anomalias"),
        dbc.Tab(label="4. Flujos Geográficos",  tab_id="tab-flujos"),
        dbc.Tab(label="5. Segmentación",        tab_id="tab-segmentacion"),
    ], id="tabs", active_tab="tab-exploracion"),

    html.Div(id="tab-content", className="mt-3")

], fluid=True)


# ── Callback principal ─────────────────────────────────────────────────────
@app.callback(Output("tab-content", "children"), Input("tabs", "active_tab"))
def render_tab(tab):
    if tab == "tab-exploracion":    return layout_exploracion()
    elif tab == "tab-redes":        return layout_redes()
    elif tab == "tab-anomalias":    return layout_anomalias()
    elif tab == "tab-flujos":       return layout_flujos()
    elif tab == "tab-segmentacion": return layout_segmentacion()
    return html.P("Vista no implementada.")

# ══════════════════════════════════════════════════════════════════════════
# VISTA 1 — Exploración General (NUEVA VERSIÓN CON 4 SECCIONES)
# ══════════════════════════════════════════════════════════════════════════

def layout_exploracion():
    """Nuevo layout con 4 secciones: H1, H2, H3 y Gráficos adicionales."""
    return dbc.Container([
        # ── Filtros globales ──────────────────────────────────────────────
        dbc.Card([
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([
                        html.Label("Departamento (destino)"),
                        dcc.Dropdown(
                            id='filtro-depto',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': d, 'value': d}
                                     for d in sorted(adj['departamento_item'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Tipo de proceso"),
                        dcc.Dropdown(
                            id='filtro-proceso',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': p, 'value': p}
                                     for p in sorted(adj['tipoprocesoseleccion'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=4),
                    dbc.Col([
                        html.Label("Tipo de proveedor"),
                        dcc.Dropdown(
                            id='filtro-tipo-prov',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': t, 'value': t}
                                     for t in sorted(adj['tipo_proveedor'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Rango de monto (S/)"),
                        dcc.RangeSlider(
                            id='filtro-monto', min=0,
                            max=int(adj['monto_adjudicado_item_soles'].max()),
                            step=100_000,
                            value=[0, int(adj['monto_adjudicado_item_soles'].max())],
                            marks={0: '0', 1_000_000: '1M', 5_000_000: '5M', 10_000_000: '10M+'})
                    ], width=12, className="mt-2")
                ])
            ])
        ], className="mb-3"),

        # ── KPIs principales ───────────────────────────────────────────────
        dbc.Row(id='kpis-exploracion', className="mb-3"),

        #  SECCIÓN H1 – Concentración del gasto y dominio geográfico
        html.H4(" H1 – Concentración del gasto y dominio geográfico", className="mt-4"),
        dbc.Row([
            dbc.Col(dcc.Graph(id='grafico-lorenz'), width=6),
            dbc.Col(dcc.Graph(id='matriz-flujos-entidad-destino'), width=6),
        ]),

        #  SECCIÓN H2 – Estacionalidad y dinámica temporal
        html.H4(" H2 – Estacionalidad y dinámica temporal", className="mt-4"),
        dbc.Row([
            dbc.Col(dcc.Graph(id='convocatorias-por-mes'), width=4),
            dbc.Col(dcc.Graph(id='ahorro-por-mes'), width=4),
            dbc.Col(dcc.Graph(id='composicion-mensual-procesos'), width=4),
        ]),

        #  SECCIÓN H3 – Eficiencia de mecanismos competitivos
        html.H4(" H3 – Eficiencia de mecanismos competitivos", className="mt-4"),
        dbc.Row([
            dbc.Col(dcc.Graph(id='boxplot-ahorro-proceso'), width=6),
            dbc.Col(dcc.Graph(id='boxplot-dias-proceso'), width=6),
        ]),

        #  SECCIÓN ADICIONAL – Gráficos de exploración inicial
        html.H4(" Gráficos adicionales (exploración inicial)", className="mt-4"),
        dbc.Row([
            dbc.Col(dcc.Graph(id='distribucion-montos'), width=6),
            dbc.Col(dcc.Graph(id='histograma-dias-bp'), width=6),
        ]),
        dbc.Row([
            dbc.Col(dcc.Graph(id='donut-tipo-proveedor'), width=4),
            dbc.Col(dcc.Graph(id='items-vs-monto-proveedor'), width=8),
        ]),
        dbc.Row([
            dbc.Col(dcc.Graph(id='top-entidades'), width=6),
            dbc.Col(dcc.Graph(id='scatter-procesos-vs-monto'), width=6),
        ]),
        dbc.Row([
            dbc.Col(dcc.Graph(id='gasto-objeto-contractual'), width=12),
        ])
    ], fluid=True)


# ── Callback único para todos los gráficos de la vista 1 ────────────────────
@app.callback(
    # KPIs
    Output('kpis-exploracion', 'children'),
    # H1
    Output('grafico-lorenz', 'figure'),
    Output('matriz-flujos-entidad-destino', 'figure'),
    # H2
    Output('convocatorias-por-mes', 'figure'),
    Output('ahorro-por-mes', 'figure'),
    Output('composicion-mensual-procesos', 'figure'),
    # H3
    Output('boxplot-ahorro-proceso', 'figure'),
    Output('boxplot-dias-proceso', 'figure'),
    # Adicionales
    Output('distribucion-montos', 'figure'),
    Output('histograma-dias-bp', 'figure'),
    Output('donut-tipo-proveedor', 'figure'),
    Output('items-vs-monto-proveedor', 'figure'),
    Output('top-entidades', 'figure'),
    Output('scatter-procesos-vs-monto', 'figure'),
    Output('gasto-objeto-contractual', 'figure'),
    Input('filtro-depto', 'value'),
    Input('filtro-proceso', 'value'),
    Input('filtro-tipo-prov', 'value'),
    Input('filtro-monto', 'value'),
)
def actualizar_exploracion_completa(depto, proceso, tipo_prov, monto_rango):
    # Filtrado base
    df = adj.copy()
    if depto != 'TODOS':
        df = df[df['departamento_item'] == depto]
    if proceso != 'TODOS':
        df = df[df['tipoprocesoseleccion'] == proceso]
    if tipo_prov != 'TODOS':
        df = df[df['tipo_proveedor'] == tipo_prov]
    df = df[df['monto_adjudicado_item_soles'].between(monto_rango[0], monto_rango[1])]

    # KPIs
    total_monto = df['monto_adjudicado_item_soles'].sum()
    n_items = len(df)
    n_proveedores = df['ruc_proveedor'].nunique()
    ahorro_medio = df['porc_adjudicado'].median()
    kpis = dbc.Row([
        dbc.Col(dbc.Card(dbc.CardBody([html.H5("Monto Total Adjudicado"), html.H3(f"S/ {total_monto/1e9:.2f}B")]), color="primary", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([html.H5("Ítems Adjudicados"), html.H3(f"{n_items:,}")]), color="info", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([html.H5("Proveedores Únicos"), html.H3(f"{n_proveedores:,}")]), color="success", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([html.H5("Mediana % Adjudicado"), html.H3(f"{ahorro_medio:.1f}%")]), color="warning", inverse=True), width=3),
    ])

    # ---------- H1: Curva de Lorenz ----------
    gasto_prov = df.groupby('ruc_proveedor')['monto_adjudicado_item_soles'].sum().sort_values(ascending=False)
    gasto_acum = gasto_prov.cumsum() / gasto_prov.sum()
    n80 = int((gasto_acum <= 0.8).sum())
    fig_lorenz = go.Figure()
    fig_lorenz.add_trace(go.Scatter(x=list(range(1, len(gasto_acum)+1)), y=gasto_acum.values * 100,
                                    mode='lines', name='Concentración real', line=dict(color='darkblue', width=3)))
    fig_lorenz.add_hline(y=80, line_dash='dash', line_color='red',
                         annotation_text=f'80% → Top {n80} ({n80/len(gasto_acum)*100:.1f}%)')
    fig_lorenz.update_layout(title='Curva de Lorenz — Concentración del gasto',
                             xaxis_title='Nº de proveedores (ordenados desc)', yaxis_title='% gasto acumulado',
                             xaxis=dict(tickformat=',d'))

    # ---------- H1: Matriz de flujos entidad → destino (dominio limeño) ----------
    # Usar columna de departamento de entidad si existe; si no, usar departamento_item como origen
    col_origen = 'departamento_entidad' if 'departamento_entidad' in df.columns else 'departamento_item'
    if col_origen in df.columns and 'departamento_item' in df.columns:
        flujo = df.groupby([col_origen, 'departamento_item']).size().reset_index(name='items')
        # Pivot para matriz de calor
        matriz = flujo.pivot(index=col_origen, columns='departamento_item', values='items').fillna(0)
        fig_matriz = go.Figure(data=go.Heatmap(
            z=matriz.values,
            x=list(matriz.columns),
            y=list(matriz.index),
            colorscale='Blues',
            hoverongaps=False,
            colorbar=dict(title='Nº ítems')
        ))
        fig_matriz.update_layout(
            title='Flujos: Departamento entidad (origen) vs Departamento destino<br><sup>Diagonal = gasto local, Lima concentra flujos externos</sup>',
            xaxis_title='Departamento destino (ítem)', yaxis_title='Departamento entidad',
            xaxis={'tickangle': 45}, height=500
        )
    else:
        fig_matriz = go.Figure().add_annotation(text="Datos insuficientes para matriz de flujos", showarrow=False)

    # ---------- H2: Convocatorias por mes ----------
    temporal = df.groupby('mes_convocatoria').agg(
        convocatorias=('monto_adjudicado_item_soles', 'count'),
        mediana_porc=('porc_adjudicado', 'median')).reset_index()
    meses = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']
    temporal['mes_nombre'] = temporal['mes_convocatoria'].map({i+1: m for i, m in enumerate(meses)})
    fig_convocatorias = px.bar(temporal, x='mes_nombre', y='convocatorias',
                               title='Convocatorias por mes', color='convocatorias',
                               color_continuous_scale='Blues', labels={'convocatorias': 'Nº convocatorias'})

    # ---------- H2: Ahorro por mes (mediana % adjudicado) ----------
    fig_ahorro_mes = px.line(temporal, x='mes_nombre', y='mediana_porc',
                             title='Mediana % adjudicado por mes', markers=True,
                             labels={'mediana_porc': '% adjudicado (mediana)'})
    fig_ahorro_mes.add_hline(y=100, line_dash='dash', line_color='red', annotation_text='Referencial')
    fig_ahorro_mes.update_traces(line_color='green', marker_color='green')

    # ---------- H2: Composición mensual de tipos de proceso (top 5 + otros) ----------
    df_proc_mes = df.groupby(['mes_convocatoria', 'tipoprocesoseleccion']).size().reset_index(name='count')
    # Obtener top 5 procesos globales
    top_procesos = df.groupby('tipoprocesoseleccion').size().nlargest(5).index.tolist()
    df_proc_mes['tipo_group'] = df_proc_mes['tipoprocesoseleccion'].apply(lambda x: x if x in top_procesos else 'Otros')
    composicion = df_proc_mes.groupby(['mes_convocatoria', 'tipo_group'])['count'].sum().reset_index()
    # Porcentaje por mes
    total_por_mes = composicion.groupby('mes_convocatoria')['count'].transform('sum')
    composicion['porcentaje'] = composicion['count'] / total_por_mes * 100
    composicion['mes_nombre'] = composicion['mes_convocatoria'].map({i+1: m for i, m in enumerate(meses)})
    fig_composicion = px.bar(composicion, x='mes_nombre', y='porcentaje', color='tipo_group',
                             title='Composición mensual de tipos de proceso (top 5 + otros)',
                             labels={'porcentaje': '% de convocatorias', 'mes_nombre': 'Mes'},
                             category_orders={'mes_nombre': meses})
    fig_composicion.update_layout(barmode='stack')

    # ---------- H3: Boxplot % adjudicado por tipo de proceso ----------
    fig_ahorro_proc = px.box(df, x='tipoprocesoseleccion', y='porc_adjudicado',
                             title='% adjudicado por tipo de proceso<br><sup>Línea roja = 100% (referencial)</sup>',
                             labels={'tipoprocesoseleccion': 'Tipo de proceso', 'porc_adjudicado': '% adjudicado'})
    fig_ahorro_proc.add_hline(y=100, line_dash='dash', line_color='red')
    fig_ahorro_proc.update_layout(xaxis_tickangle=-45)

    # ---------- H3: Boxplot días hasta buena pro por tipo de proceso ----------
    fig_dias_proc = px.box(df, x='tipoprocesoseleccion', y='dias_hasta_buenapro',
                           title='Días hasta buena pro por tipo de proceso',
                           labels={'tipoprocesoseleccion': 'Tipo de proceso', 'dias_hasta_buenapro': 'Días'})
    fig_dias_proc.update_layout(xaxis_tickangle=-45)

    # ---------- Adicional 1: Distribución de montos adjudicados ----------
    bins = [0, 1000, 10000, 50000, 100000, 500000, 1_000_000, df['monto_adjudicado_item_soles'].max()]
    labels_bins = ['<1k', '1k-10k', '10k-50k', '50k-100k', '100k-500k', '500k-1M', '>1M']
    df['rango_monto'] = pd.cut(df['monto_adjudicado_item_soles'], bins=bins, labels=labels_bins, right=False)
    dist_montos = df.groupby('rango_monto', observed=False).size().reset_index(name='count')
    fig_dist_montos = px.bar(dist_montos, x='rango_monto', y='count',
                             title='Cantidad de ítems por rango de monto adjudicado',
                             labels={'count': 'Nº de ítems', 'rango_monto': 'Rango de monto (S/)'})

    # ---------- Adicional 2: Histograma de días hasta buena pro ----------
    fig_hist_dias = px.histogram(df, x='dias_hasta_buenapro', nbins=50,
                                 title='Distribución de días entre convocatoria y buena pro',
                                 labels={'dias_hasta_buenapro': 'Días'}, color_discrete_sequence=['steelblue'])

    # ---------- Adicional 3: Donut tipo de proveedor ----------
    tipo_counts = df['tipo_proveedor'].value_counts().reset_index()
    tipo_counts.columns = ['tipo', 'count']
    fig_donut = px.pie(tipo_counts, names='tipo', values='count', hole=0.4,
                       title='Distribución de ítems por tipo de proveedor')

    # ---------- Adicional 4: Items vs monto total por tipo proveedor ----------
    items_monto = df.groupby('tipo_proveedor').agg(
        items=('monto_adjudicado_item_soles', 'count'),
        monto_total=('monto_adjudicado_item_soles', 'sum')
    ).reset_index()
    fig_items_monto = go.Figure()
    fig_items_monto.add_trace(go.Bar(x=items_monto['tipo_proveedor'], y=items_monto['items'],
                                     name='Nº ítems', yaxis='y', marker_color='lightblue'))
    fig_items_monto.add_trace(go.Scatter(x=items_monto['tipo_proveedor'], y=items_monto['monto_total'] / 1e6,
                                         name='Monto total (S/ millones)', yaxis='y2', mode='lines+markers',
                                         marker_color='red', line=dict(width=2)))
    fig_items_monto.update_layout(
        title='Comparación: Nº de ítems vs Monto total por tipo de proveedor',
        yaxis=dict(title='Nº de ítems'),
        yaxis2=dict(title='Monto total (millones S/)', overlaying='y', side='right'),
        legend=dict(x=0, y=1.1, orientation='h')
    )

    # ---------- Adicional 5: Top 10 entidades por monto adjudicado ----------
    top_entidades = df.groupby('entidad')['monto_adjudicado_item_soles'].sum().nlargest(10).reset_index()
    fig_top_ent = px.bar(top_entidades, x='monto_adjudicado_item_soles', y='entidad', orientation='h',
                         title='Top 10 entidades por monto total adjudicado',
                         labels={'monto_adjudicado_item_soles': 'Monto total (S/)', 'entidad': ''},
                         color='monto_adjudicado_item_soles', color_continuous_scale='Viridis')

    # ---------- Adicional 6: Scatter cantidad procesos vs monto total por entidad ----------
    scatter_data = df.groupby('entidad').agg(
        num_items=('monto_adjudicado_item_soles', 'count'),
        monto_total=('monto_adjudicado_item_soles', 'sum'),
        monto_promedio=('monto_adjudicado_item_soles', 'mean')
    ).reset_index()
    fig_scatter = px.scatter(scatter_data, x='num_items', y='monto_total', size='monto_promedio',
                             hover_name='entidad', title='Relación: Nº de procesos vs Monto total por entidad',
                             labels={'num_items': 'Nº de ítems', 'monto_total': 'Monto total adjudicado (S/)',
                                     'monto_promedio': 'Monto promedio por ítem'},
                             color='monto_promedio', color_continuous_scale='Plasma', log_x=True, log_y=True)

    # ---------- Adicional 7: Gasto por objeto contractual (tarta) ----------
    gasto_objeto = df.groupby('objetocontractual')['monto_adjudicado_item_soles'].sum().reset_index()
    fig_objeto = px.pie(gasto_objeto, values='monto_adjudicado_item_soles', names='objetocontractual',
                        title='Distribución del gasto por objeto contractual')

    return (kpis, fig_lorenz, fig_matriz,
            fig_convocatorias, fig_ahorro_mes, fig_composicion,
            fig_ahorro_proc, fig_dias_proc,
            fig_dist_montos, fig_hist_dias, fig_donut, fig_items_monto,
            fig_top_ent, fig_scatter, fig_objeto)


# ══════════════════════════════════════════════════════════════════════════
# VISTA 2 — Análisis de Redes
# ══════════════════════════════════════════════════════════════════════════

def layout_redes():
    todos_nodos = sorted(metricas['nodo'].unique())
    return dbc.Container([
        dbc.Row([
            dbc.Col([
                html.Label("Mostrar top N nodos por PageRank"),
                dcc.Slider(id='slider-red-n', min=10, max=100, step=10, value=20,
                           marks={i: str(i) for i in range(10, 110, 10)}),
                html.Hr(),
                html.Label("O buscar nodo específico:", style={'font-weight': 'bold'}),
                dcc.Dropdown(id='buscar-nodo',
                             options=[{'label': n[:40], 'value': n} for n in todos_nodos],
                             placeholder="Escribe un proveedor o entidad...",
                             clearable=True, searchable=True),
                html.Button("Reset (volver a top N)", id="btn-reset-nodo",
                            className="mt-2 btn btn-secondary"),
                html.Div(id='grafo-info', className="mt-2 text-muted")
            ], width=3),
            dbc.Col([
                cyto.Cytoscape(
                    id='grafo-red',
                    layout={'name': 'cose', 'animate': False, 'idealEdgeLength': 100,
                            'nodeRepulsion': 10000, 'gravity': 0.1, 'numIter': 1000,
                            'fit': True, 'padding': 30},
                    style={'width': '100%', 'height': '700px', 'border': '1px solid #ccc'},
                    stylesheet=[
                        {'selector': 'node',
                         'style': {'label': 'data(label)', 'width': 'data(size)', 'height': 'data(size)',
                                   'background-color': 'data(color)', 'font-size': '8px',
                                   'text-valign': 'center', 'text-halign': 'center',
                                   'border-width': 1, 'border-color': '#333'}},
                        {'selector': 'edge',
                         'style': {'width': 'data(weight)', 'line-color': '#aaa',
                                   'opacity': 0.7, 'curve-style': 'bezier'}},
                        {'selector': 'node:selected',
                         'style': {'border-width': 3, 'border-color': 'gold'}},
                    ],
                    userZoomingEnabled=True, userPanningEnabled=True,
                    zoom=1, minZoom=0.1, maxZoom=3)
            ], width=6),
            dbc.Col([
                html.H5("Información del nodo seleccionado", className="text-center"),
                html.Div(id='node-info-panel',
                         children="Haz clic en un nodo o búscalo arriba para ver detalles"),
                html.Hr(),
                html.H6("Relaciones con otros nodos:", className="mt-2"),
                html.Div(id='node-neighbors-list',
                         style={'max-height': '500px', 'overflow-y': 'auto'})
            ], width=3)
        ]),
        dbc.Row([dbc.Col(dcc.Graph(id='tabla-pagerank'), width=12)])
    ], fluid=True)


@app.callback(
    Output('grafo-red',    'elements'),
    Output('tabla-pagerank','figure'),
    Output('grafo-info',   'children'),
    Input('slider-red-n',  'value'),
    Input('buscar-nodo',   'value'),
    Input('btn-reset-nodo','n_clicks'),
    prevent_initial_call=False
)
def actualizar_red(n_top, nodo_buscado, reset_clicks):
    ctx = dash.callback_context
    if ctx.triggered and ctx.triggered[0]['prop_id'].split('.')[0] == 'btn-reset-nodo':
        nodo_buscado = None

    if nodo_buscado:
        vecinos = set(aristas[aristas['source'] == nodo_buscado]['target'].tolist() +
                      aristas[aristas['target'] == nodo_buscado]['source'].tolist())
        nodos_finales = list(set([nodo_buscado]).union(vecinos))
        modo = f"Búsqueda: {nodo_buscado[:40]} y {len(vecinos)} vecino(s)"
    else:
        top_nodos = set(metricas.nlargest(n_top, 'pagerank')['nodo'].tolist())
        vecinos = set()
        for nodo in top_nodos:
            vecinos.update(aristas[aristas['source'] == nodo]['target'].tolist())
            vecinos.update(aristas[aristas['target'] == nodo]['source'].tolist())
        nodos_finales = list(top_nodos.union(vecinos))[:1000]
        modo = f"Top {n_top}: {len(top_nodos)} principales + {len(vecinos)} vecinos"

    ar = aristas[aristas['source'].isin(nodos_finales) & aristas['target'].isin(nodos_finales)].copy()
    if len(ar) == 0:
        nodes = [{'data': {'id': 'x', 'label': 'Sin relaciones', 'size': 40, 'color': '#ccc'}}]
        return nodes, go.Figure(), f"{modo} — Sin aristas."

    df_m = metricas[metricas['nodo'].isin(nodos_finales)].copy()
    faltantes = set(nodos_finales) - set(df_m['nodo'])
    if faltantes:
        df_falt = pd.DataFrame({'nodo': list(faltantes), 'pagerank': 0, 'degree': 0,
                                'betweenness': 0, 'monto_total': 0, 'porc_adj_medio': 100,
                                'prop_cd': 0, 'comunidad': -1})
        df_m = pd.concat([df_m, df_falt], ignore_index=True)

    proveedores_set = set(adj['proveedor'].unique())
    top100_set      = set(metricas.nlargest(100, 'pagerank')['nodo'].tolist())
    pr_max = df_m['pagerank'].max(); pr_min = df_m['pagerank'].min()
    nodes = []
    for _, row in df_m.iterrows():
        size = 15 + 45 * (np.log1p(row['pagerank']) - np.log1p(pr_min)) / (np.log1p(pr_max) - np.log1p(pr_min) + 1e-9)
        size = max(12, min(65, size))
        if row['nodo'] in proveedores_set:
            color = '#e74c3c' if row['nodo'] in top100_set else '#ff7f0e'
        else:
            color = '#1f77b4'
        nodes.append({'data': {'id': row['nodo'], 'label': row['nodo'][:18], 'size': size, 'color': color}})

    max_m = ar['monto'].max(); min_m = ar['monto'].min()
    edges = []
    for _, r in ar.iterrows():
        w = 1 + 4 * (np.log1p(r['monto']) - np.log1p(min_m)) / (np.log1p(max_m) - np.log1p(min_m) + 1e-9)
        edges.append({'data': {'source': r['source'], 'target': r['target'], 'weight': max(1, min(5, w))}})

    top10 = df_m.nlargest(10, 'pagerank')[['nodo', 'pagerank', 'degree']]
    fig_tabla = go.Figure(data=[go.Table(
        header=dict(values=['Nodo', 'PageRank', 'Degree'], fill_color='navy', font_color='white'),
        cells=dict(values=[top10['nodo'].str[:35], top10['pagerank'].round(5), top10['degree'].round(0)]))])
    fig_tabla.update_layout(title='Top 10 nodos por PageRank')
    return nodes + edges, fig_tabla, f"{modo} | {len(nodes)} nodos | {len(edges)} aristas"


@app.callback(
    Output('node-info-panel',     'children'),
    Output('node-neighbors-list', 'children'),
    Input('grafo-red',   'tapNode'),
    Input('buscar-nodo', 'value')
)
def display_node_info(tap_node, search_node):
    node_id = search_node if search_node else (
        tap_node['data']['id'] if tap_node and 'data' in tap_node else None)
    if not node_id:
        return "Haz clic en un nodo o búscalo arriba.", ""

    es_proveedor = node_id in adj['proveedor'].unique()
    metric = metricas[metricas['nodo'] == node_id]
    porc_adj_medio = metric['porc_adj_medio'].values[0] if not metric.empty else None

    header = dbc.Card([
        dbc.CardHeader(html.H6("PROVEEDOR" if es_proveedor else "ENTIDAD", className="mb-0")),
        dbc.CardBody([
            html.H5(node_id),
            html.P(f"% Adjudicado medio: {porc_adj_medio:.1f}%" if porc_adj_medio else "N/A"),
        ])
    ], color="danger" if es_proveedor else "primary", outline=True)

    aristas_nodo = aristas[(aristas['source'] == node_id) | (aristas['target'] == node_id)].copy()
    if aristas_nodo.empty:
        return header, html.P("Sin relaciones.")

    neighbors = [{'neighbor': r['target'] if r['source'] == node_id else r['source'],
                  'monto': r['monto'], 'count': r['count']}
                 for _, r in aristas_nodo.iterrows()]
    neighbors.sort(key=lambda x: x['monto'], reverse=True)
    items = [html.Li(f"{i}. {nb['neighbor'][:50]} — S/ {nb['monto']:,.0f} ({nb['count']} contratos)",
                     style={'margin-bottom': '6px', 'border-bottom': '1px solid #eee'})
             for i, nb in enumerate(neighbors[:30], 1)]
    total_m = sum(nb['monto'] for nb in neighbors)
    content = html.Div([
        html.Ul(items, style={'list-style-type': 'none', 'padding-left': '0'}),
        html.P(f"Total: S/ {total_m:,.0f} en {len(neighbors)} relaciones", className="small text-muted")
    ])
    return header, content


# ══════════════════════════════════════════════════════════════════════════
# VISTA 3 — Detección de Anomalías (H5)
# Hipótesis: procesos con plazos cortos, baja competencia y montos extremos
# tienen mayor anomaly_score según el Isolation Forest preentrenado.
# ══════════════════════════════════════════════════════════════════════════

def layout_anomalias():
    return dbc.Container([
        # ── Fila de filtros ────────────────────────────────────────────────
        dbc.Card([
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([
                        html.Label("Departamento"),
                        dcc.Dropdown(
                            id='filtro-anomalia-depto',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': d, 'value': d}
                                     for d in sorted(adj['departamento_item'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Tipo de proceso"),
                        dcc.Dropdown(
                            id='filtro-anomalia-proceso',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': p, 'value': p}
                                     for p in sorted(adj['tipoprocesoseleccion'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=4),
                    dbc.Col([
                        html.Label("Objeto contractual"),
                        dcc.Dropdown(
                            id='filtro-anomalia-objeto',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': o, 'value': o}
                                     for o in sorted(adj['objetocontractual'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Umbral de riesgo (percentil mínimo)"),
                        dcc.Slider(id='slider-umbral-anomalia', min=50, max=99, step=1, value=80,
                                   marks={50: '50%', 70: '70%', 90: '90%', 99: '99%'})
                    ], width=12, className="mt-2"),
                ])
            ])
        ], className="mb-3"),

        # ── KPIs de anomalías ──────────────────────────────────────────────
        dbc.Row(id='kpis-anomalias', className="mb-3"),

        # ── Scatter principal ──────────────────────────────────────────────
        dbc.Row([
            dbc.Col([
                html.H6(" Scatter: Días hasta BP vs Monto — color = score de riesgo",
                        className="text-muted"),
                dcc.Graph(id='scatter-anomalias')
            ], width=8),
            dbc.Col([
                html.H6(" Distribución del score de riesgo", className="text-muted"),
                dcc.Graph(id='hist-anomaly-score')
            ], width=4),
        ]),

        # ── Barras de score por tipo de proceso ────────────────────────────
        dbc.Row([
            dbc.Col([
                html.H6(" Score medio de riesgo por tipo de proceso (H5: procesos menos "
                        "competitivos deben tener mayor score)", className="text-muted mt-3"),
                dcc.Graph(id='bar-score-proceso')
            ], width=6),
            dbc.Col([
                html.H6(" Score medio de riesgo por departamento", className="text-muted mt-3"),
                dcc.Graph(id='bar-score-depto')
            ], width=6),
        ]),

        # ── Tabla de procesos de alto riesgo ──────────────────────────────
        dbc.Row([
            dbc.Col(html.H5(" Procesos con mayor score de riesgo (sobre el umbral seleccionado)",
                            className="mt-3"), width=12),
            dbc.Col(
                dash_table.DataTable(
                    id='tabla-anomalias',
                    columns=[
                        {'name': 'Entidad',          'id': 'entidad'},
                        {'name': 'Tipo proceso',     'id': 'tipoprocesoseleccion'},
                        {'name': 'Objeto',           'id': 'objetocontractual'},
                        {'name': 'Monto Ref. (S/)',  'id': 'monto_referencial_item_soles',
                         'type': 'numeric', 'format': {'specifier': ',.0f'}},
                        {'name': 'Días hasta BP',    'id': 'dias_hasta_buenapro'},
                        {'name': '% Adjudicado',     'id': 'porc_adjudicado'},
                        {'name': 'Score Riesgo',     'id': 'anomaly_score'},
                        {'name': 'Departamento',     'id': 'departamento_item'},
                    ],
                    sort_action='native', filter_action='native',
                    page_size=15, page_action='native',
                    # Filas rojas si score >= 80, amarillas si >= 60
                    style_data_conditional=[
                        {'if': {'filter_query': '{anomaly_score} >= 80'},
                         'backgroundColor': '#ffcccc', 'color': '#900'},
                        {'if': {'filter_query': '{anomaly_score} >= 60 && {anomaly_score} < 80'},
                         'backgroundColor': '#fff3cc', 'color': '#664'},
                    ],
                    style_header={'backgroundColor': 'navy', 'color': 'white', 'fontWeight': 'bold'},
                    style_cell={'textAlign': 'left', 'fontSize': '12px', 'padding': '4px 8px'},
                ), width=12)
        ])
    ], fluid=True)


@app.callback(
    Output('kpis-anomalias',      'children'),
    Output('scatter-anomalias',   'figure'),
    Output('hist-anomaly-score',  'figure'),
    Output('bar-score-proceso',   'figure'),
    Output('bar-score-depto',     'figure'),
    Output('tabla-anomalias',     'data'),
    Input('filtro-anomalia-depto',   'value'),
    Input('filtro-anomalia-proceso', 'value'),
    Input('filtro-anomalia-objeto',  'value'),
    Input('slider-umbral-anomalia',  'value'),
)
def actualizar_anomalias(depto, proceso, objeto, umbral_pct):
    # ── Filtrado ───────────────────────────────────────────────────────────
    df = adj.dropna(subset=['anomaly_score']).copy()
    if depto   != 'TODOS': df = df[df['departamento_item']    == depto]
    if proceso != 'TODOS': df = df[df['tipoprocesoseleccion'] == proceso]
    if objeto  != 'TODOS': df = df[df['objetocontractual']    == objeto]

    if df.empty:
        fig_empty = go.Figure().add_annotation(text="Sin datos con los filtros aplicados",
                                               showarrow=False)
        kpis = dbc.Row([dbc.Col(dbc.Alert("Sin datos", color="warning"))])
        return kpis, fig_empty, fig_empty, fig_empty, fig_empty, []

    # ── Umbral dinámico (percentil) ────────────────────────────────────────
    umbral_valor = df['anomaly_score'].quantile(umbral_pct / 100)
    df_alto = df[df['anomaly_score'] >= umbral_valor].sort_values('anomaly_score', ascending=False)

    # ── KPIs ──────────────────────────────────────────────────────────────
    n_total  = len(df)
    n_alto   = len(df_alto)
    pct_alto = n_alto / n_total * 100 if n_total > 0 else 0
    score_medio = df['anomaly_score'].mean()
    monto_riesgo = df_alto['monto_adjudicado_item_soles'].sum()

    kpis = dbc.Row([
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H5("Procesos analizados"), html.H3(f"{n_total:,}")
        ]), color="primary", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H5(f"Alto riesgo (≥ p{umbral_pct})"), html.H3(f"{n_alto:,} ({pct_alto:.1f}%)")
        ]), color="danger", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H5("Score medio"), html.H3(f"{score_medio:.1f}/100")
        ]), color="warning", inverse=True), width=3),
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H5("Monto en riesgo"), html.H3(f"S/ {monto_riesgo/1e6:.1f}M")
        ]), color="info", inverse=True), width=3),
    ])

    # ── Scatter ────────────────────────────────────────────────────────────
    muestra = df.sample(min(5000, len(df)), random_state=42)
    fig_scatter = px.scatter(
        muestra,
        x='dias_hasta_buenapro', y='monto_adjudicado_item_soles',
        color='anomaly_score',
        color_continuous_scale=[[0, 'green'], [0.5, 'yellow'], [1, 'red']],
        range_color=[0, 100],
        hover_data=['entidad', 'tipoprocesoseleccion', 'porc_adjudicado', 'departamento_item'],
        title='Mapa de riesgo: Días hasta BP vs Monto adjudicado',
        log_y=True,
        labels={'anomaly_score': 'Score Riesgo',
                'dias_hasta_buenapro': 'Días hasta buena pro',
                'monto_adjudicado_item_soles': 'Monto adjudicado (S/, escala log)'}
    )
    # Línea vertical en mediana de días (referencia de plazos cortos)
    median_dias = df['dias_hasta_buenapro'].median()
    fig_scatter.add_vline(x=median_dias, line_dash='dash', line_color='gray',
                          annotation_text=f'Mediana: {median_dias:.0f} días')
    # Sombrear umbral
    fig_scatter.add_hline(y=0, annotation_text="")
    fig_scatter.update_layout(coloraxis_colorbar=dict(title='Score<br>Riesgo'))

    # ── Histograma del score ───────────────────────────────────────────────
    fig_hist = px.histogram(
        df, x='anomaly_score', nbins=40,
        title='Distribución del score de riesgo',
        color_discrete_sequence=['#e74c3c'],
        labels={'anomaly_score': 'Score de riesgo', 'count': 'Frecuencia'}
    )
    fig_hist.add_vline(x=umbral_valor, line_dash='dash', line_color='navy',
                       annotation_text=f'Umbral p{umbral_pct} = {umbral_valor:.1f}')
    fig_hist.update_layout(showlegend=False)

    # ── Barras por tipo de proceso ─────────────────────────────────────────
    # H5: Contratación Directa y Adjudicación Simplificada deben tener mayor score
    score_proceso = (df.groupby('tipoprocesoseleccion')['anomaly_score']
                     .mean().reset_index()
                     .sort_values('anomaly_score', ascending=True))
    # Colorear diferente los procesos menos competitivos
    procesos_riesgo = {'Contratación Directa', 'Adjudicación Simplificada'}
    score_proceso['color'] = score_proceso['tipoprocesoseleccion'].apply(
        lambda x: '#e74c3c' if x in procesos_riesgo else '#3498db')
    fig_bar_proc = go.Figure()
    fig_bar_proc.add_trace(go.Bar(
        x=score_proceso['anomaly_score'],
        y=score_proceso['tipoprocesoseleccion'],
        orientation='h',
        marker_color=score_proceso['color'],
        text=score_proceso['anomaly_score'].round(1),
        textposition='outside'
    ))
    fig_bar_proc.update_layout(
        title='Score medio de riesgo por tipo de proceso<br><sup>Rojo = procesos de baja competencia (H5)</sup>',
        xaxis_title='Score medio', yaxis_title='',
        showlegend=False, margin=dict(l=200)
    )

    # ── Barras por departamento ────────────────────────────────────────────
    score_depto = (df.groupby('departamento_item')['anomaly_score']
                   .mean().reset_index()
                   .sort_values('anomaly_score', ascending=False)
                   .head(20))
    fig_bar_depto = px.bar(
        score_depto, x='departamento_item', y='anomaly_score',
        title='Top 20 departamentos por score medio de riesgo',
        color='anomaly_score',
        color_continuous_scale=['#2ecc71', '#f39c12', '#e74c3c'],
        labels={'anomaly_score': 'Score medio', 'departamento_item': 'Departamento'}
    )
    fig_bar_depto.update_layout(xaxis_tickangle=-45, showlegend=False)

    # ── Tabla ──────────────────────────────────────────────────────────────
    cols_tabla = ['entidad', 'tipoprocesoseleccion', 'objetocontractual',
                  'monto_referencial_item_soles', 'dias_hasta_buenapro',
                  'porc_adjudicado', 'anomaly_score', 'departamento_item']
    tabla_data = df_alto[cols_tabla].head(200).round(2).to_dict('records')

    return kpis, fig_scatter, fig_hist, fig_bar_proc, fig_bar_depto, tabla_data


# =============================================================================
# VISTA 4 — FLUJOS GEOGRÁFICOS (H6)
# =============================================================================

def layout_flujos():
    """Layout de la pestaña de flujos geográficos y fuga de capital."""
    return dbc.Container([
        dbc.Card([
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([
                        html.Label("Departamento de análisis (fuga)"),
                        dcc.Dropdown(
                            id='filtro-flujo-depto',
                            options=[{'label': d, 'value': d}
                                     for d in sorted(adj['departamento_item'].dropna().unique())],
                            value='PIURA', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Objeto contractual"),
                        dcc.Dropdown(
                            id='filtro-flujo-objeto',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': o, 'value': o}
                                     for o in sorted(adj['objetocontractual'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Tipo de proceso"),
                        dcc.Dropdown(
                            id='filtro-flujo-proceso',
                            options=[{'label': 'Todos', 'value': 'TODOS'}] +
                                    [{'label': p, 'value': p}
                                     for p in sorted(adj['tipoprocesoseleccion'].dropna().unique())],
                            value='TODOS', clearable=False)
                    ], width=3),
                    dbc.Col([
                        html.Label("Top N flujos en mapa"),
                        dcc.Slider(id='top-flujos-n', min=10, max=80, step=10, value=30,
                                   marks={10: '10', 30: '30', 50: '50', 80: '80'}),
                        dcc.Checklist(
                            id='solo-fuga',
                            options=[{'label': ' Mostrar solo flujos hacia Lima', 'value': 'S'}],
                            value=[], className="mt-2")
                    ], width=3),
                ])
            ])
        ], className="mb-3"),

        dbc.Row([
            dbc.Col(dcc.Graph(id='flow-map', style={'height': '620px'}), width=8),
            dbc.Col([
                html.Div(id='panel-fuga-capital', className="mb-3"),
                html.Div(id='test-estadistico')
            ], width=4)
        ]),

        dbc.Row([
            dbc.Col(html.H6(" Matriz Origen-Destino: % adjudicado medio", className="text-muted mt-3")),
            dbc.Col(dcc.Graph(id='matriz-od-mejorada', style={'height': '550px'}), width=12)
        ]),

        dbc.Row([
            dbc.Col(html.H6(" Proveedor local vs Lima: ¿quién adjudica más caro?", className="text-muted mt-3")),
            dbc.Col(dcc.Graph(id='boxplot-local-vs-lima', style={'height': '500px'}), width=12)
        ]),

        dbc.Row([
            dbc.Col(html.H6(" Sankey: fuga de capital regional hacia Lima", className="text-muted mt-3")),
            dbc.Col(dcc.Graph(id='sankey-fuga'), width=12)
        ])
    ], fluid=True)


@app.callback(
    Output('flow-map', 'figure'),
    Output('matriz-od-mejorada', 'figure'),
    Output('boxplot-local-vs-lima', 'figure'),
    Output('panel-fuga-capital', 'children'),
    Output('test-estadistico', 'children'),
    Output('sankey-fuga', 'figure'),
    Input('filtro-flujo-depto', 'value'),
    Input('filtro-flujo-objeto', 'value'),
    Input('filtro-flujo-proceso', 'value'),
    Input('top-flujos-n', 'value'),
    Input('solo-fuga', 'value'),
)
def actualizar_flujos(depto_sel, objeto, proceso, top_n, solo_fuga):
    try:
        # ---- 1. Filtrado de datos ----
        # Determinar columna de origen: si no existe 'departamento_entidad', usar 'departamento_item'
        col_origen = 'departamento_entidad' if 'departamento_entidad' in adj.columns else 'departamento_item'
        df = adj.dropna(subset=[col_origen, 'departamento_proveedor', 'departamento_item',
                                'monto_adjudicado_item_soles', 'porc_adjudicado']).copy()
        if objeto != 'TODOS':
            df = df[df['objetocontractual'] == objeto]
        if proceso != 'TODOS':
            df = df[df['tipoprocesoseleccion'] == proceso]

        empty_fig = go.Figure().add_annotation(text="Sin datos con los filtros aplicados", showarrow=False)
        if df.empty:
            panel_vacio = dbc.Alert("Sin datos disponibles", color="warning")
            return empty_fig, empty_fig, empty_fig, panel_vacio, panel_vacio, empty_fig

        # ---- 2. Flow map ----
        flujo = df.groupby([col_origen, 'departamento_proveedor']).agg(
            monto_total=('monto_adjudicado_item_soles', 'sum'),
            count=('monto_adjudicado_item_soles', 'count'),
            porc_medio=('porc_adjudicado', 'mean')
        ).reset_index()
        flujo.columns = ['origen', 'destino', 'monto_total', 'count', 'porc_medio']
        flujo = flujo[flujo['monto_total'] > 0]

        if solo_fuga and 'S' in solo_fuga:
            flujo = flujo[flujo['destino'] == 'LIMA']
        else:
            flujo = flujo.nlargest(top_n, 'monto_total')

        fig_flow = go.Figure()
        if DEPT_COORDS and not flujo.empty:
            monto_max = flujo['monto_total'].max()
            for _, row in flujo.iterrows():
                orig, dest = row['origen'], row['destino']
                if orig not in DEPT_COORDS or dest not in DEPT_COORDS:
                    continue
                lat0, lon0 = DEPT_COORDS[orig]
                lat1, lon1 = DEPT_COORDS[dest]
                t = np.linspace(0, 1, 50)
                lat_ctrl = (lat0 + lat1) / 2 + 1.5
                lon_ctrl = (lon0 + lon1) / 2
                lat_c = (1-t)**2 * lat0 + 2*(1-t)*t * lat_ctrl + t**2 * lat1
                lon_c = (1-t)**2 * lon0 + 2*(1-t)*t * lon_ctrl + t**2 * lon1
                width = 1 + 7 * (np.log1p(row['monto_total']) / (np.log1p(monto_max) + 1e-9))
                porc = row['porc_medio']
                if porc <= 95:
                    color = '#2ecc71'
                elif porc >= 105:
                    color = '#e74c3c'
                else:
                    color = '#f39c12'
                fig_flow.add_trace(go.Scattergeo(
                    lon=lon_c, lat=lat_c, mode='lines',
                    line=dict(width=width, color=color), opacity=0.75,
                    name=f"{orig}→{dest}",
                    text=f"<b>{orig} → {dest}</b><br>Monto: S/ {row['monto_total']:,.0f}<br>"
                         f"Contratos: {row['count']}<br>% adj. medio: {row['porc_medio']:.1f}%",
                    hoverinfo='text'
                ))
            # Puntos de departamentos
            lats = [v[0] for v in DEPT_COORDS.values()]
            lons = [v[1] for v in DEPT_COORDS.values()]
            names = list(DEPT_COORDS.keys())
            fig_flow.add_trace(go.Scattergeo(
                lon=lons, lat=lats, mode='markers+text',
                marker=dict(size=6, color='black'),
                text=names, textposition='top center',
                textfont=dict(size=8), hoverinfo='skip', showlegend=False
            ))
            fig_flow.update_layout(
                title="Flow Map — Verde: % adj ≤ 95% (ahorro) | Naranja: 95-105% | Rojo: ≥ 105% (sobrecosto)",
                geo=dict(scope='south america', projection_type='mercator',
                         lataxis_range=[-20, 0], lonaxis_range=[-82, -68],
                         showcoastlines=True, coastlinecolor='gray',
                         showland=True, landcolor='rgb(240,240,240)',
                         showocean=True, oceancolor='rgb(200,220,255)'),
                showlegend=False, margin=dict(l=0, r=0, t=50, b=0)
            )
        else:
            fig_flow.add_annotation(text="No hay coordenadas o flujos", showarrow=False)

        # ---- 3. Matriz OD ----
        od = df.groupby([col_origen, 'departamento_proveedor']).agg(
            items=('monto_adjudicado_item_soles', 'count'),
            porc_medio=('porc_adjudicado', 'mean')
        ).reset_index()
        od.columns = ['entidad_dept', 'prov_dept', 'items', 'porc_medio']
        if not od.empty:
            od_pivot = od.pivot(index='entidad_dept', columns='prov_dept', values='porc_medio').fillna(100)
            od_items = od.pivot(index='entidad_dept', columns='prov_dept', values='items').fillna(0)
            fig_od = go.Figure(data=go.Heatmap(
                z=od_pivot.values, x=list(od_pivot.columns), y=list(od_pivot.index),
                colorscale=[[0.0, '#2ecc71'], [0.45, '#a8e6a0'], [0.5, 'white'], [0.55, '#f5a9a9'], [1.0, '#e74c3c']],
                zmid=100, zmin=80, zmax=120,
                text=od_pivot.round(1).values, texttemplate='%{text}%',
                hovertemplate='Entidad (origen): %{y}<br>Proveedor (destino): %{x}<br>% adj. medio: %{z:.1f}%<br>Ítems: %{customdata}<extra></extra>',
                customdata=od_items.values, colorbar=dict(title='% adj.')
            ))
            fig_od.update_layout(
                title='Matriz OD: Departamento entidad vs Departamento proveedor<br><sup>Verde = ahorro (<100%), Rojo = sobrecosto (>100%)</sup>',
                xaxis_title='Departamento del proveedor', yaxis_title='Departamento de la entidad',
                xaxis={'tickangle': 45}, height=550)
        else:
            fig_od = empty_fig

        # ---- 4. Boxplots Local vs Lima ----
        df_box = df.dropna(subset=['departamento_item', 'departamento_proveedor', 'porc_adjudicado']).copy()
        df_box['categoria'] = np.where(
            df_box['departamento_proveedor'] == df_box['departamento_item'], 'Local',
            np.where(df_box['departamento_proveedor'] == 'LIMA', 'Lima', 'Otros'))
        df_box = df_box[df_box['categoria'].isin(['Local', 'Lima'])]

        # Filtrar departamentos con al menos 5 obs en cada categoría
        deptos_validos = []
        for d in df_box['departamento_item'].unique():
            sub = df_box[df_box['departamento_item'] == d]
            if sub['categoria'].value_counts().min() >= 5:
                deptos_validos.append(d)
        df_box_f = df_box[df_box['departamento_item'].isin(deptos_validos)]

        if not df_box_f.empty:
            fig_box = px.box(
                df_box_f, x='categoria', y='porc_adjudicado',
                facet_col='departamento_item', facet_col_wrap=5,
                color='categoria',
                color_discrete_map={'Local': '#2ecc71', 'Lima': '#e74c3c'},
                title='% Adjudicado: Proveedor Local vs Lima por departamento<br><sup>H6: Si Lima tiene % mayor → sobrecosto por distancia</sup>',
                labels={'porc_adjudicado': '% adjudicado', 'categoria': 'Tipo proveedor'},
                points=False
            )
            fig_box.add_hline(y=100, line_dash='dash', line_color='black', annotation_text='Referencial (100%)')
            fig_box.update_layout(height=500, showlegend=True)
            fig_box.update_yaxes(range=[70, 130])
        else:
            fig_box = go.Figure().add_annotation(text="Datos insuficientes (<5 obs. por grupo en algún departamento)", showarrow=False)

        # ---- 5. Panel de fuga de capital (departamento seleccionado) ----
        df_depto = df[df['departamento_item'] == depto_sel].copy()
        es_lima = df_depto['departamento_proveedor'] == 'LIMA'
        total = df_depto['monto_adjudicado_item_soles'].sum()
        fuga = df_depto[es_lima]['monto_adjudicado_item_soles'].sum()
        pct_fuga = (fuga / total * 100) if total > 0 else 0
        porc_local = df_depto[~es_lima]['porc_adjudicado'].median()
        porc_lima = df_depto[es_lima]['porc_adjudicado'].median()
        diff = (porc_lima - porc_local) if (pd.notna(porc_local) and pd.notna(porc_lima)) else None

        color_fuga = "danger" if pct_fuga > 50 else ("warning" if pct_fuga > 30 else "success")
        if diff is not None:
            color_diff = "danger" if diff > 5 else ("warning" if diff > 0 else "success")
            texto_diff = f"{diff:+.1f} pp ({'⬆ Sobrecosto' if diff > 0 else '⬇ Ahorro'})"
        else:
            color_diff, texto_diff = "secondary", "Sin datos suficientes"

        panel_fuga = dbc.Card([
            dbc.CardHeader(html.H6(f" Análisis de fuga — {depto_sel}", className="mb-0")),
            dbc.CardBody([
                html.P(f"Monto total ejecutado:", className="mb-0 small text-muted"),
                html.H5(f"S/ {total/1e6:.1f}M", className="mb-2"),
                dbc.Progress(value=pct_fuga, max=100, color=color_fuga, className="mb-1",
                             label=f"{pct_fuga:.1f}% a Lima"),
                html.P(f"Pagado a Lima: S/ {fuga/1e6:.1f}M ({pct_fuga:.1f}%)", className="mb-3 small"),
                html.Hr(),
                html.P("% adj. medio proveedor LOCAL:", className="mb-0 small text-muted"),
                html.H6(f"{porc_local:.1f}%" if pd.notna(porc_local) else "Sin datos", className="text-success mb-1"),
                html.P("% adj. medio proveedor LIMA:", className="mb-0 small text-muted"),
                html.H6(f"{porc_lima:.1f}%" if pd.notna(porc_lima) else "Sin datos", className="text-danger mb-1"),
                html.Hr(),
                dbc.Badge(f"Diferencia Lima vs local: {texto_diff}", color=color_diff, className="fs-6")
            ])
        ], color="light", outline=True, className="mb-2")

        # ---- 6. Test estadístico Mann-Whitney ----
        grupo_local = df_depto[~es_lima]['porc_adjudicado'].dropna()
        grupo_lima = df_depto[es_lima]['porc_adjudicado'].dropna()
        if len(grupo_local) >= 5 and len(grupo_lima) >= 5:
            stat, p_val = stats.mannwhitneyu(grupo_local, grupo_lima, alternative='two-sided')
            sig = p_val < 0.05
            ic_local = np.percentile(grupo_local, [2.5, 97.5])
            ic_lima = np.percentile(grupo_lima, [2.5, 97.5])
            color_test = "danger" if (sig and diff is not None and diff > 0) else ("success" if (sig and diff is not None and diff <= 0) else "warning")
            interpretacion = (f"Diferencia SIGNIFICATIVA (p = {p_val:.4f} < 0.05). "
                              f"{'H6 CONFIRMADA: Lima adjudica más caro.' if (diff or 0) > 0 else 'Lima adjudica más barato.'}"
                              if sig else f"Diferencia NO significativa (p = {p_val:.4f} ≥ 0.05). H6 no confirmada para {depto_sel}.")
            test_panel = dbc.Card([
                dbc.CardHeader(html.H6(" Test Mann-Whitney — H6", className="mb-0")),
                dbc.CardBody([
                    dbc.Alert(interpretacion, color=color_test, className="mb-2 small"),
                    html.P(f"U-stat = {stat:.0f} | p-valor = {p_val:.4f}", className="mb-1 small"),
                    html.P("IC 95% proveedores locales:", className="mb-0 small text-muted"),
                    html.P(f"{ic_local[0]:.1f}% – {ic_local[1]:.1f}%", className="mb-1 small"),
                    html.P("IC 95% proveedores Lima:", className="mb-0 small text-muted"),
                    html.P(f"{ic_lima[0]:.1f}% – {ic_lima[1]:.1f}%", className="mb-1 small"),
                ])
            ], color="light", outline=True)
        else:
            test_panel = dbc.Card([
                dbc.CardHeader(html.H6(" Test Mann-Whitney", className="mb-0")),
                dbc.CardBody(dbc.Alert(f"Datos insuficientes: {len(grupo_local)} obs. locales / {len(grupo_lima)} obs. Lima (mínimo 5 por grupo).", color="secondary", className="mb-0 small"))
            ], color="light", outline=True)

        # ---- 7. Sankey de fuga hacia Lima ----
        df_sankey = df[df['departamento_proveedor'] == 'LIMA'].copy()
        if not df_sankey.empty:
            fuga_agg = df_sankey.groupby('departamento_item')['monto_adjudicado_item_soles'].sum().reset_index()
            fuga_agg = fuga_agg.sort_values('monto_adjudicado_item_soles', ascending=False).head(15)
            destinos = fuga_agg['departamento_item'].tolist()
            nodos = destinos + ['LIMA']
            nodo_idx = {n: i for i, n in enumerate(nodos)}
            colores_nodos = ['#3498db'] * len(destinos) + ['#e74c3c']
            fig_sankey = go.Figure(data=[go.Sankey(
                node=dict(label=nodos, pad=15, thickness=20, color=colores_nodos),
                link=dict(
                    source=[nodo_idx[r['departamento_item']] for _, r in fuga_agg.iterrows()],
                    target=[nodo_idx['LIMA']] * len(fuga_agg),
                    value=fuga_agg['monto_adjudicado_item_soles'].tolist(),
                    label=[f"S/ {v/1e6:.1f}M" for v in fuga_agg['monto_adjudicado_item_soles']],
                    color='rgba(231, 76, 60, 0.3)'
                )
            )])
            fig_sankey.update_layout(
                title=f"Flujo de dinero de regiones hacia Lima (total: S/ {df_sankey['monto_adjudicado_item_soles'].sum()/1e6:.0f}M)",
                height=450)
        else:
            fig_sankey = go.Figure().add_annotation(text="Sin flujos hacia Lima con los filtros aplicados", showarrow=False)

        return fig_flow, fig_od, fig_box, panel_fuga, test_panel, fig_sankey

    except Exception as e:
        import traceback
        print("ERROR en Vista 4:", traceback.format_exc())
        fig_err = go.Figure().add_annotation(text=f"Error interno: {str(e)}", showarrow=False)
        panel_err = dbc.Alert(f"Error: {str(e)}", color="danger")
        return fig_err, fig_err, fig_err, panel_err, panel_err, fig_err


# =============================================================================
# VISTA 5 — SEGMENTACIÓN DE PROVEEDORES (H7)
# =============================================================================

def layout_segmentacion():
    """Layout de la pestaña de segmentación de proveedores."""
    # Asegurar columnas para t-SNE (calcular PCA si no existen)
    if 'tsne_x' not in prov_cl.columns:
        from sklearn.decomposition import PCA
        from sklearn.preprocessing import StandardScaler
        features = ['total_monto', 'porc_adj_medio', 'prop_contratacion_directa', 'anomaly_score_medio']
        features = [f for f in features if f in prov_cl.columns]
        if features:
            scaler = StandardScaler()
            X = scaler.fit_transform(prov_cl[features].fillna(0))
            pca = PCA(n_components=2)
            coords = pca.fit_transform(X)
            prov_cl['tsne_x'] = coords[:, 0]
            prov_cl['tsne_y'] = coords[:, 1]
        else:
            prov_cl['tsne_x'] = prov_cl.index % 100
            prov_cl['tsne_y'] = prov_cl.index // 100

    # Crear columna prop_subasta_inversa si no existe
    if 'prop_subasta_inversa' not in prov_cl.columns:
        prov_cl['prop_subasta_inversa'] = 0  # valor por defecto, se puede mejorar

    # Rellenar NaNs
    prov_cl['anomaly_score_medio'] = prov_cl['anomaly_score_medio'].fillna(0)
    prov_cl['porc_adj_medio'] = prov_cl['porc_adj_medio'].fillna(100)
    prov_cl['prop_contratacion_directa'] = prov_cl['prop_contratacion_directa'].fillna(0)

    cluster_labels = {
        0: "Cluster 0 — Bajo volumen, eficientes",
        1: "Cluster 1 — Alto volumen, mixtos",
        2: "Cluster 2 — Alto riesgo (CD frecuente)",
        3: "Cluster 3 — Subasta inversa, bajo costo"
    }
    vars_posibles = {
        'porc_adj_medio': '% Adjudicado medio',
        'prop_contratacion_directa': '% Contratación Directa',
        'prop_subasta_inversa': '% Subasta Inversa',
        'anomaly_score_medio': 'Score Riesgo medio',
        'num_items': 'Nº de ítems',
        'total_monto': 'Monto total (S/)',
    }
    vars_radar_opciones = [{'label': v, 'value': k} for k, v in vars_posibles.items() if k in prov_cl.columns]

    return dbc.Container([
        dbc.Card([
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([
                        html.Label("Cluster a analizar"),
                        dcc.Dropdown(
                            id='filtro-cluster',
                            options=[{'label': 'Todos los clusters', 'value': -1}] +
                                    [{'label': v, 'value': k} for k, v in cluster_labels.items()],
                            value=-1, clearable=False)
                    ], width=4),
                    dbc.Col([
                        html.Label("Variables para el radar comparativo"),
                        dcc.Dropdown(
                            id='radar-vars',
                            options=vars_radar_opciones,
                            value=[o['value'] for o in vars_radar_opciones[:4]],
                            multi=True)
                    ], width=8),
                ])
            ])
        ], className="mb-3"),

        dbc.Row(id='kpis-cluster', className="mb-3"),

        dbc.Row([
            dbc.Col(dcc.Graph(id='scatter-tsne'), width=7),
            dbc.Col(dcc.Graph(id='radar-cluster'), width=5),
        ]),

        dbc.Row([
            dbc.Col(dcc.Graph(id='violin-riesgo-cluster'), width=6),
            dbc.Col(dcc.Graph(id='scatter-cd-vs-si'), width=6),
        ]),

        dbc.Row([
            dbc.Col(html.H5(" Proveedores del cluster seleccionado", className="mt-3")),
            dbc.Col(dash_table.DataTable(
                id='tabla-prov-cluster',
                columns=[
                    {'name': 'Proveedor', 'id': 'proveedor'},
                    {'name': 'Departamento', 'id': 'departamento'},
                    {'name': 'Cluster', 'id': 'cluster'},
                    {'name': 'Total Monto (S/)', 'id': 'total_monto', 'type': 'numeric', 'format': {'specifier': ',.0f'}},
                    {'name': '% Adj. Medio', 'id': 'porc_adj_medio'},
                    {'name': '% Cont. Directa', 'id': 'prop_contratacion_directa'},
                    {'name': 'Score Riesgo', 'id': 'anomaly_score_medio'},
                ] + ([{'name': '% Subasta Inversa', 'id': 'prop_subasta_inversa'}] if 'prop_subasta_inversa' in prov_cl.columns else []),
                sort_action='native', filter_action='native',
                page_size=12, page_action='native',
                style_data_conditional=[
                    {'if': {'filter_query': '{cluster} = 2'}, 'backgroundColor': '#ffcccc'},
                    {'if': {'filter_query': '{cluster} = 0'}, 'backgroundColor': '#d5f5e3'},
                ],
                style_header={'backgroundColor': 'navy', 'color': 'white', 'fontWeight': 'bold'},
                style_cell={'textAlign': 'left', 'fontSize': '12px', 'padding': '4px 8px'},
            ), width=12)
        ])
    ], fluid=True)


@app.callback(
    Output('kpis-cluster', 'children'),
    Output('scatter-tsne', 'figure'),
    Output('radar-cluster', 'figure'),
    Output('violin-riesgo-cluster', 'figure'),
    Output('scatter-cd-vs-si', 'figure'),
    Output('tabla-prov-cluster', 'data'),
    Input('filtro-cluster', 'value'),
    Input('radar-vars', 'value'),
)
def actualizar_segmentacion(cluster_sel, radar_vars):
    try:
        df = prov_cl.copy()
        colores = {0: '#3498db', 1: '#2ecc71', 2: '#e74c3c', 3: '#f39c12'}

        # Asegurar columna log_total_monto para usar como tamaño
        if 'total_monto' in df.columns:
            df['log_total_monto'] = np.log10(df['total_monto'].clip(lower=1))

        df_filtrado = df if cluster_sel == -1 else df[df['cluster'] == cluster_sel]

        # ---- KPIs ----
        if cluster_sel == -1:
            kpis_rows = []
            for cl in sorted(df['cluster'].unique()):
                sub = df[df['cluster'] == cl]
                kpis_rows.append(dbc.Col(
                    dbc.Card(dbc.CardBody([
                        html.H6(f"Cluster {cl}"),
                        html.P(f"{len(sub):,} proveedores", className="mb-0 small"),
                        html.P(f"S/ {sub['total_monto'].sum()/1e6:.1f}M", className="mb-0 small"),
                        html.P(f"% adj. medio: {sub['porc_adj_medio'].mean():.1f}%", className="mb-0 small"),
                        html.P(f"% CD: {sub['prop_contratacion_directa'].mean():.1f}%", className="mb-0 small"),
                        html.P(f"Score riesgo: {sub['anomaly_score_medio'].mean():.1f}", className="mb-0 small"),
                    ]), color=['primary','success','danger','warning'][cl % 4], inverse=True),
                    width=3))
            kpis = dbc.Row(kpis_rows)
        else:
            res = df_filtrado.agg({
                'ruc_proveedor': 'count',
                'total_monto': 'sum',
                'porc_adj_medio': 'mean',
                'prop_contratacion_directa': 'mean',
                'anomaly_score_medio': 'mean'
            })
            kpis = dbc.Row([
                dbc.Col(dbc.Card(dbc.CardBody([html.H5("Proveedores"), html.H3(f"{int(res['ruc_proveedor']):,}")]), color="primary", inverse=True), width=3),
                dbc.Col(dbc.Card(dbc.CardBody([html.H5("Monto total"), html.H3(f"S/ {res['total_monto']/1e6:.1f}M")]), color="info", inverse=True), width=3),
                dbc.Col(dbc.Card(dbc.CardBody([html.H5("% adj. promedio"), html.H3(f"{res['porc_adj_medio']:.1f}%")]), color="warning", inverse=True), width=3),
                dbc.Col(dbc.Card(dbc.CardBody([html.H5("Score riesgo medio"), html.H3(f"{res['anomaly_score_medio']:.1f}/100")]), color="danger", inverse=True), width=3),
            ])

        # ---- t-SNE scatter ----
        col_x = 'tsne_x' if 'tsne_x' in df.columns else 'pca_x'
        col_y = 'tsne_y' if 'tsne_y' in df.columns else 'pca_y'
        titulo_proj = "t-SNE" if 'tsne_x' in df.columns else "PCA"
        fig_tsne = px.scatter(
            df, x=col_x, y=col_y,
            color=df['cluster'].astype(str),
            size='total_monto', size_max=35,
            hover_data=['proveedor', 'ruc_proveedor', 'porc_adj_medio', 'prop_contratacion_directa', 'anomaly_score_medio'],
            title=f'Segmentación de proveedores — {titulo_proj} 2D',
            color_discrete_map={str(k): v for k, v in colores.items()},
            labels={'color': 'Cluster'}
        )
        if cluster_sel != -1:
            df_sel = df[df['cluster'] == cluster_sel]
            max_m = df_sel['total_monto'].max()
            m_size = (df_sel['total_monto'] / (max_m + 1e-9) * 30 + 5).clip(5, 40)
            fig_tsne.add_trace(go.Scatter(
                x=df_sel[col_x], y=df_sel[col_y], mode='markers',
                marker=dict(size=m_size, color='rgba(0,0,0,0)', line=dict(width=2, color='black')),
                name=f'Cluster {cluster_sel} seleccionado', hoverinfo='skip'
            ))
        fig_tsne.update_layout(legend_title='Cluster')

        # ---- Radar chart ----
        if not radar_vars:
            radar_vars = ['porc_adj_medio', 'prop_contratacion_directa']
        vars_ok = [v for v in radar_vars if v in df.columns]
        if not vars_ok:
            fig_radar = go.Figure().add_annotation(text="Variables no disponibles", showarrow=False)
        else:
            radar_data = df.groupby('cluster')[vars_ok].mean().reset_index()
            for var in vars_ok:
                mn, mx = radar_data[var].min(), radar_data[var].max()
                radar_data[var + '_n'] = ((radar_data[var] - mn) / (mx - mn) if mx > mn else 0.5)
            labels_radar = [
                {'porc_adj_medio': '% Adj.', 'prop_contratacion_directa': '% CD',
                 'prop_subasta_inversa': '% SI', 'anomaly_score_medio': 'Score',
                 'num_items': 'Nº Ítems', 'total_monto': 'Monto'}.get(v, v)
                for v in vars_ok]
            fig_radar = go.Figure()
            for _, row in radar_data.iterrows():
                cl = int(row['cluster'])
                vals = [row[v + '_n'] for v in vars_ok] + [row[vars_ok[0] + '_n']]
                cats = labels_radar + [labels_radar[0]]
                fig_radar.add_trace(go.Scatterpolar(
                    r=vals, theta=cats, fill='toself',
                    name=f'Cluster {cl}', line_color=colores.get(cl, 'gray')))
            fig_radar.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 1.1])),
                title='Perfil por cluster (normalizado 0-1)',
                legend=dict(orientation='h', y=-0.2))

        # ---- Violín de score de riesgo ----
        fig_violin = px.violin(
            df, x=df['cluster'].astype(str), y='anomaly_score_medio',
            color=df['cluster'].astype(str),
            color_discrete_map={str(k): v for k, v in colores.items()},
            box=True, points=False,
            title='Distribución del score de riesgo por cluster<br><sup>H7: Cluster 2 debería tener el score más alto</sup>',
            labels={'x': 'Cluster', 'anomaly_score_medio': 'Score de riesgo medio'}
        )
        fig_violin.add_hline(y=df['anomaly_score_medio'].mean(), line_dash='dash',
                             line_color='black', annotation_text='Media global')
        fig_violin.update_layout(showlegend=False)

        # ---- Scatter CD vs Subasta Inversa ----
        col_si = 'prop_subasta_inversa' if 'prop_subasta_inversa' in df.columns else 'porc_adj_medio'
        label_si = '% Subasta Inversa' if col_si == 'prop_subasta_inversa' else '% Adj. medio'
        fig_cd_si = px.scatter(
            df,
            x='prop_contratacion_directa', y=col_si,
            color=df['cluster'].astype(str),
            size='total_monto', size_max=25,
            color_discrete_map={str(k): v for k, v in colores.items()},
            hover_data=['proveedor', 'anomaly_score_medio'],
            title=f'% Contratación Directa vs {label_si} por proveedor<br><sup>H7: Cluster 2 arriba-izquierda (alto CD, bajo SI)</sup>',
            labels={'prop_contratacion_directa': '% Contratación Directa', col_si: label_si, 'color': 'Cluster'}
        )
        fig_cd_si.update_layout(legend_title='Cluster')

        # ---- Tabla ----
        cols_tabla = ['proveedor', 'departamento', 'cluster', 'total_monto', 'porc_adj_medio', 'prop_contratacion_directa', 'anomaly_score_medio']
        if 'prop_subasta_inversa' in df.columns:
            cols_tabla.insert(6, 'prop_subasta_inversa')
        cols_tabla = [c for c in cols_tabla if c in df_filtrado.columns]
        tabla_data = df_filtrado.sort_values('anomaly_score_medio', ascending=False).head(150)[cols_tabla].round(2).to_dict('records')

        return kpis, fig_tsne, fig_radar, fig_violin, fig_cd_si, tabla_data

    except Exception as e:
        import traceback
        print("ERROR en Vista 5:", traceback.format_exc())
        fig_err = go.Figure().add_annotation(text=f"Error interno: {str(e)}", showarrow=False)
        panel_err = dbc.Alert(f"Error: {str(e)}", color="danger")
        # Devolver elementos vacíos pero con la misma estructura
        return panel_err, fig_err, fig_err, fig_err, fig_err, []
# ── Punto de entrada ───────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, port=8050)