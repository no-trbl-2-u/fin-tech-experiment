Four folder tabs joined to one bordered panel, for screens 900px and wider. You provide: which tab is current, the view inside `ck-panel`, and on a track view the close button.

- Order is fixed: Traders, Trends, Architecture, Real money. Each tab carries its icon.
- The three tracks have no tab. A track opens from its card on Traders, and Traders stays the current tab while a track is open.
- A track view carries `ck-close` at the panel's upper right: a 48px `ink` circle with a `bg` cross. It goes back to Traders; Esc does the same. No other view has it.
- Mark the current tab with `aria-current="page"`. It takes the page ground `bg`, a 3px `ink` top edge and bold text, and breaks the panel's top line so tab and panel read as one folder.
- Other tabs sit on `trough`.
- `ck-panel` follows the tabs directly: 1px `rule` border, `radius-lg` on every corner but the top left, 20px padding. The checks strip and the whole view go inside it. No shadow.
- One row, never wrapped.
- Below 900px do not render Tabs, the panel border or the close button. `PhoneNav` takes over.
- Each tab is a real link and at least 44px tall.
