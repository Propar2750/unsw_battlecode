<!-- Source: https://game.battlecode.au/docs/kelp-and-portals (fetched 2026-09-21) -->

# Kelp and Portals

Kelp and portals exist on the edges between tiles, not the tiles themselves. This includes the edges along the map border.

> **Interactive replay:** This poor dragon travels through a portal, straight into kelp.

Starting map:

```
MAP 13 7
TILE_COUNT 0
EDGE_COUNT 4
DRAGON_COUNT 1
EDGE 93 1 -1
EDGE 102 2 0
EDGE 106 2 0
EDGE 109 1 -1
DRAGON 0 3 2 3 1 3 0 3
```

## Kelp

Kelp is the first type of special edge. Their job is to function as barriers; in particular, a dragon cannot pass from one tile to another across a kelp edge. If it tries, it dies (*hit wall*) and drops [pearls](death.md) like any other dead dragon.

Kelp is a plant. There are no other special properties of kelp.

**Python**

```python
def is_safe(direction: unswbc.Direction) -> bool:
    here = ct.get_position()
    tile = ct.get_tile(here)
    if tile is None:
        return False

    edge = tile.get_edge(direction)
    if edge.get_edge_type() == unswbc.EdgeType.KELP:
        return False

    ahead = ct.get_tile(here.add_dir(direction))
    return ahead is None or ahead.get_dragon() is None
```

**C**

```c
bool is_safe(UnswbcController const* ct, UnswbcDirection direction)
{
    UnswbcPosition here = unswbc_position(ct);
    UnswbcTile const* tile = unswbc_tile(ct, here);
    if (!tile)
    {
        return false;
    }

    UnswbcEdge const* edge = unswbc_edge(tile, direction);
    if (!unswbc_passable(edge))
    {
        return false;
    }

    UnswbcTile const* ahead = unswbc_tile(ct, unswbc_add(here, direction));
    UnswbcEntity const* entity = unswbc_entity(ahead);
    return !entity || entity->type != UNSWBC_ENTITY_DRAGON;
}
```

**C++**

```cpp
bool is_safe(unswbc::Controller const& ct, unswbc::Direction direction)
{
    auto const here = ct.get_position();
    auto const* tile = ct.get_tile(here);
    if (!tile)
    {
        return false;
    }

    if (!tile->get_edge(direction).is_passable())
    {
        return false;
    }

    auto const* ahead = ct.get_tile(here.add_dir(direction));
    return !ahead || !ahead->get_dragon();
}
```

## Portals

Portals are the second type of special edge, and they allow for quick traversal of the map, conditional on your bravery. Each portal has an ID, which is an almost-unique non-negative integer. Exactly one other portal shares the same ID: these two portals are connected.

There are a couple constraints on connected portals. A pair of connected portals are guaranteed to have the same orientation (i.e. both lying along a vertical edge or a horizontal edge). Furthermore, both portals either lie on the map's line of symmetry, or both lie off it. This ensures that each portal maps to exactly one other portal without ambiguity.

Portals are double-sided, so you can enter from either side. Entering a portal from the left causes the head of your dragon to emerge from the right, and vice versa. The corresponding behaviour for vertically oriented portals is left as an exercise for you.

Dragons cannot see through to the other side of portals (see [Vision](vision.md)), so it usually won't know what's on the other side.

[Sonar](sonar.md) travels through portals.

**Python**

```python
edge = tile.get_edge(direction)
if edge.get_edge_type() == unswbc.EdgeType.PORTAL:
    ct.output_log(f"portal {edge.get_portal_id()} to the {direction.value}")
```

**C**

```c
UnswbcEdge const* edge = unswbc_edge(tile, direction);
if (unswbc_is_portal(edge))
{
    char note[32];
    snprintf(note, sizeof note, "portal %d to the %c", unswbc_portal_id(edge), (char)direction);
    unswbc_log(note);
}
```

**C++**

```cpp
auto const& edge = tile->get_edge(direction);
if (edge.is_portal())
{
    ct.output_log("portal", edge.get_portal_id(), "to the", direction);
}
```

[PreviousPearls](pearls.md) [NextVision](vision.md)
