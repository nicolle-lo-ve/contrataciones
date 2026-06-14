const map = new maplibregl.Map({
    container: 'map',

    style: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',

    center: [-75.0152, -9.1899],
    zoom: 4.8
});

map.addControl(new maplibregl.NavigationControl());

map.on('load', () => {

    map.addSource('awards', {
        type: 'geojson',
        data: 'peru_awards.geojson',

        cluster: true,
        clusterRadius: 50,
        clusterMaxZoom: 12
    });

    map.addLayer({
        id: 'clusters',
        type: 'circle',
        source: 'awards',
        filter: ['has', 'point_count'],

        paint: {
            'circle-color': '#3B82F6',
            'circle-radius': [
                'step',
                ['get', 'point_count'],
                18,
                100,
                25,
                1000,
                35
            ]
        }
    });

    map.addLayer({
        id: 'cluster-count',
        type: 'symbol',
        source: 'awards',
        filter: ['has', 'point_count'],

        layout: {
            'text-field': ['get', 'point_count'],
            'text-size': 12
        }
    });

    map.addLayer({
        id: 'unclustered',
        type: 'circle',
        source: 'awards',
        filter: ['!', ['has', 'point_count']],

        paint: {
            'circle-color': '#EF4444',
            'circle-radius': 5,
            'circle-stroke-width': 1,
            'circle-stroke-color': '#fff'
        }
    });

});

const tooltip = document.getElementById("tooltip");

map.on('mousemove', 'unclustered', e => {

    const p = e.features[0].properties;

    tooltip.style.display = "block";

    tooltip.style.left = e.point.x + 15 + "px";
    tooltip.style.top = e.point.y + 15 + "px";

    tooltip.innerHTML = `
        <b>Entidad:</b> ${p.buyer_name}<br>
        <b>Proveedor:</b> ${p.supplier_name}<br>
        <b>Monto:</b> S/ ${Number(p.award_amount).toLocaleString()}<br>
        <b>Fecha:</b> ${p.award_date}<br>
        <b>Tipo:</b> ${p.procurement_type}<br>
        <b>Unidad:</b> ${p.unit_name}
    `;
});

map.on('mouseleave', 'unclustered', () => {
    tooltip.style.display = "none";
});