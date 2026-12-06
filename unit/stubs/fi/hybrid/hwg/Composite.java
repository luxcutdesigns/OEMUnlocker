package fi.hybrid.hwg;
public class Composite extends Drawable {
  public boolean addDrawable(Drawable d, int z) { return false; }
  public boolean removeDrawable(Drawable d) { return false; }
  public void clearDrawables() {}
  public void setModulateColor(int c) {}
}
