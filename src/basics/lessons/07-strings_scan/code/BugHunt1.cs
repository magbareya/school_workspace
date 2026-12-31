// This file has one deliberate bug. Expected output: c-a-r-
using System;

class Program
{
    public static string AddDashes(string s)
    {
        string res = "";
        for (int i = 0; i <= s.Length; i++)
        {
            res = res + s[i] + "-";
        }
        return res;
    }

    public static void Main()
    {
        Console.WriteLine(AddDashes("car"));
    }
}
