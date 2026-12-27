# How the walkthrough is put together

**State:** describes the page as it is built. One rule holds everywhere: look, select, open, go back.

| You do | You get |
|---|---|
| Point at something | Its name and its job in one line |
| Press it once | It is selected: what it got, did and passed on in the request that is playing |
| Press it again, double-click it or press Enter | You go inside it |
| Press Esc or Back | You go out, to the camera, step and section you left |

## One hierarchy

Homie, then a department, a machine, a class, a function, its inner parts, and at last the code. Every file belongs
to exactly one department. A machine is a class or a module of Homie, and its class name stands beside it. People are
only the people of the house.

## Three layers

1. **Real life:** the whole home and what happens there.
2. **Touchpoints:** every way in and out. A patch opens into its parts and the steps of its program.
3. **Inside:** the departments, the line of one request, one machine at work, its inner parts, the code.

A request keeps its place when you change the layer.

## One detail sheet

Every part has the same sections in the same order. A section opens when it is asked for, and an empty one says why it
is empty.

## Nothing at once

A view starts with a picture, one sentence and a few names. Everything else comes on demand. Pictures are 3D where a
place or a mechanism is shown, and flat where something is read.

## Every place has an address

`#real/<scenario>`, `#touch/<point>/<step>`, `#inside/<view>/<route>/<step>`, and `~<part>` behind any of them for an
opened part. So a place can be sent to somebody else.
