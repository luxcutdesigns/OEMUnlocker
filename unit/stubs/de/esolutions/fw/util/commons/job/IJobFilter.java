package de.esolutions.fw.util.commons.job;
public interface IJobFilter { IJobFilter getNext(); void setNext(IJobFilter f); void enqueue(Job j, int n); void dump(java.io.PrintStream p); }
