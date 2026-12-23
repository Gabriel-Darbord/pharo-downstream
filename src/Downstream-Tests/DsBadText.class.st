"
I am the text of an exception, and I fail when somebody asks for it.

```smalltalk
Error new messageText: DsBadText new; signal
```
"
Class {
	#name : 'DsBadText',
	#superclass : 'Object',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'converting' }
DsBadText >> asString [

	^ 1 / 0
]
