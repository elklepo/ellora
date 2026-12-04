#!/usr/bin/env python3
"""Export filled native copper geometry for local connectivity/stitch studies."""
import json
import sys
import pcbnew as pcb


def ring(chain):
    return [[v / 1e6 for v in (chain.CPoint(i).x, chain.CPoint(i).y)]
            for i in range(chain.PointCount())]


def polygons(poly):
    return [dict(exterior=ring(poly.COutline(n)),
                 holes=[ring(poly.CHole(n, h)) for h in range(poly.HoleCount(n))])
            for n in range(poly.OutlineCount())]


b = pcb.LoadBoard(sys.argv[1])
b.BuildConnectivity()
pcb.ZONE_FILLER(b).Fill(b.Zones())
layers = [(layer, b.GetLayerName(layer)) for layer in b.GetEnabledLayers().CuStack()]
items = []
for obj in list(b.GetTracks()) + [p for f in b.GetFootprints() for p in f.Pads()]:
    entry = dict(uuid=obj.m_Uuid.AsString(), net=obj.GetNetname(), layers={},
                 position=[obj.GetPosition().x / 1e6, obj.GetPosition().y / 1e6])
    if isinstance(obj, pcb.PAD):
        entry['ref'] = obj.GetParentFootprint().GetReference() + '.' + obj.GetNumber()
        entry['drill'] = [obj.GetDrillSize().x / 1e6, obj.GetDrillSize().y / 1e6]
    elif isinstance(obj, pcb.PCB_VIA):
        entry['via'] = True
        entry['drill'] = [obj.GetDrillValue() / 1e6] * 2
    for layer, name in layers:
        if obj.IsOnLayer(layer):
            poly = pcb.SHAPE_POLY_SET()
            obj.TransformShapeToPolygon(poly, layer, 0, pcb.FromMM(.001), pcb.ERROR_OUTSIDE)
            entry['layers'][name] = polygons(poly)
    items.append(entry)
for zone in b.Zones():
    if zone.GetIsRuleArea():
        continue
    for layer, name in layers:
        if zone.IsOnLayer(layer):
            for i, poly in enumerate(polygons(zone.GetFilledPolysList(layer))):
                items.append(dict(uuid=zone.m_Uuid.AsString() + ':' + str(i), net=zone.GetNetname(),
                                  zone=True, layers={name: [poly]}))
for zone in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]:
    if zone.GetIsRuleArea():
        items.append(dict(uuid=zone.m_Uuid.AsString(), net='', keepout=True,
                          tracks=zone.GetDoNotAllowTracks(), vias=zone.GetDoNotAllowVias(),
                          layers={name: polygons(zone.Outline()) for layer, name in layers
                                  if zone.IsOnLayer(layer)}))
with open(sys.argv[2], 'w') as f:
    json.dump(items, f)
