/*
 * StreamBlock whose hidden blocks (see NumeriqueStreamBlock in numerique_gouv/blocks.py) are not
 * offered in the "+" menu. The menu lists groupedChildBlockDefs, while existing blocks are rendered
 * from childBlockDefsByName, which the parent constructor builds from all of them.
 */
class NumeriqueStreamBlockDefinition extends window.wagtailStreamField.blocks.StreamBlockDefinition {
  constructor(name, groupedChildBlockDefs, initialChildStates, meta) {
    super(name, groupedChildBlockDefs, initialChildStates, meta);
    const hiddenBlocks = new Set(meta.hiddenBlocks || []);
    this.groupedChildBlockDefs = groupedChildBlockDefs
      .map(([group, childBlockDefs]) => [group, childBlockDefs.filter((childBlockDef) => !hiddenBlocks.has(childBlockDef.name))])
      .filter(([, childBlockDefs]) => childBlockDefs.length);
  }
}

window.telepath.register("numerique_gouv.blocks.StreamBlock", NumeriqueStreamBlockDefinition);
