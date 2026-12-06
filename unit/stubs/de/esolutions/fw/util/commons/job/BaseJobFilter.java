package de.esolutions.fw.util.commons.job;
public class BaseJobFilter implements IJobFilter {
  public BaseJobFilter() {}
  public IJobFilter getNext() { return null; } public void setNext(IJobFilter f) {}
  public void enqueue(Job j, int n) {} public void dump(java.io.PrintStream p) {}
}
